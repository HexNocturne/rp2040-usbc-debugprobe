#!/usr/bin/env python3
"""Replay compiled RP2040 PIO words at the Rev B's capped SWCLK rate."""
import argparse
from collections import deque
import json
import re
from pathlib import Path

CLOCK_KHZ = 1000
SYS_CLOCK_KHZ = 125000
CYCLE_NS = 1e6 * ((SYS_CLOCK_KHZ + 4 * CLOCK_KHZ - 1) // (4 * CLOCK_KHZ)) / SYS_CLOCK_KHZ


class StateMachine:
    def __init__(self, header):
        stream = header.split("probe_program_instructions[] = {", 1)[1].split("};", 1)[0]
        self.words = [int(v, 16) for v in re.findall(r"^\s*0x([0-9a-f]+),", stream, re.M)]
        self.labels = {key: int(val) for key, val in
                       re.findall(r"#define probe_offset_(\w+) (\d+)u", header)}
        self.wrap = int(re.search(r"^#define probe_wrap (\d+)", header, re.M)[1])
        self.pc = self.labels["get_next_cmd"]
        self.x = self.y = self.osr = self.isr = self.clock = self.cycles = 0
        self.direction = self.host_drive = False
        self.data = 1
        self.rising, self.events, self.rx = [], [], []
        self.tx, self.target = deque(), deque()

    def command(self, name, count, drive, value=None):
        self.tx.append(((count - 1) & 255) | (int(drive) * 0x300) | (self.labels[name] << 10))
        if value is not None:
            self.tx.append(value)

    def run(self):
        for _ in range(4096):
            word = self.words[self.pc]
            op, side, delay = word >> 13, (word >> 11) & 3, (word >> 8) & 7
            if side & 2:
                high = side & 1
                if high and not self.clock:
                    self.rising.append((self.cycles, self.direction, self.data if self.host_drive else None))
                self.clock = high
            next_pc = self.labels["get_next_cmd"] if self.pc == self.wrap else self.pc + 1
            if op == 0:
                cond = (word >> 5) & 7
                if cond == 0 or (cond == 2 and self.x != 0) or (cond == 3 and self.y == 0):
                    next_pc = word & 31
                if cond == 2:
                    self.x = (self.x - 1) & 0xffffffff
                if cond not in {0, 2, 3}:
                    raise AssertionError(hex(word))
            elif op == 3:
                count = word & 31
                value, self.osr = self.osr & ((1 << count) - 1), self.osr >> count
                target = (word >> 5) & 7
                if target == 0:
                    self.data = value
                elif target == 1:
                    self.x = value
                elif target == 2:
                    self.y = value
                elif target == 4:
                    self.host_drive = bool(value)
                    self.events.append((self.cycles, "host", value))
                elif target == 5:
                    next_pc = value
                else:
                    raise AssertionError(hex(word))
            elif op == 4:
                if word & 0x80:
                    if not self.tx:
                        return
                    self.osr = self.tx.popleft()
                else:
                    self.rx.append(self.isr)
                    self.isr = 0
            elif op == 7:
                assert word & 0xe0 == 0
                self.direction = bool(word & 31)
                self.events.append((self.cycles, "dir", int(self.direction)))
            elif op == 2:
                assert word & 0xff == 1 and not self.direction and not self.host_drive
                self.isr = (self.isr >> 1) | (self.target.popleft() << 31)
            else:
                assert op == 5 and word & 0xff == 0x42
            assert not self.host_drive or self.direction, (self.pc, self.events)
            self.cycles += 1 + delay
            self.pc = next_pc
        raise AssertionError("PIO did not reach command idle")


def lsb_bits(value, count):
    return [(value >> bit) & 1 for bit in range(count)]


def replay(header):
    evidence = []
    for turnaround in range(1, 5):
        for operation in ('read-ok', 'write-ok', 'wait', 'fault'):
            sm = StateMachine(header)
            request = 0x81 if operation == "write-ok" else 0xa5
            ack = {'read-ok': 1, 'write-ok': 1, 'wait': 2, 'fault': 4}[operation]
            data = 0x935acc7d
            parity = bin(data).count("1") & 1
            sm.command('write_cmd', 8, True, request)
            sm.command('read_cmd', turnaround + 3, False)
            sm.target.extend([0] * turnaround + lsb_bits(ack, 3))
            expected = lsb_bits(request, 8) + [None] * (turnaround + 3)
            if operation == 'read-ok':
                sm.command('read_cmd', 32, False)
                sm.command('read_cmd', 1, False)
                sm.target.extend(lsb_bits(data, 32) + [parity])
                expected += [None] * 33
            sm.command('turnaround_cmd', turnaround, False, 0)
            expected += [None] * turnaround
            if operation == 'write-ok':
                sm.command('write_cmd', 32, True, data)
                sm.command('write_cmd', 1, True, parity)
                expected += lsb_bits(data, 32) + [parity]
            sm.command('write_cmd', 8, True, 0)
            sm.command('get_next_cmd', 0, False)
            expected += [0] * 8
            sm.run()
            assert [value for _, _, value in sm.rising] == expected
            assert sm.rx[0] >> (32 - 3) == ack
            if operation == 'read-ok':
                assert sm.rx[1:] == [data, parity << 31]
            assert not sm.tx and not sm.target and not (sm.direction or sm.host_drive or sm.clock)
            write_guards, read_guards = [], []
            for i, (cycle, signal, value) in enumerate(sm.events):
                if signal == 'host' and value:
                    write_guards.append((cycle - sm.events[i - 1][0]) * CYCLE_NS)
                if signal == 'dir' and not value:
                    read_guards.append((cycle - sm.events[i - 1][0]) * CYCLE_NS)
            assert min(write_guards) >= 14 and min(read_guards) > 0
            evidence.append(dict(operation=operation, turnaroundClocks=turnaround,
                                 sampledAck=ack, clockCycles=len(expected),
                                 minimumDirToHostDriveNs=min(write_guards),
                                 minimumHostReleaseToDirNs=min(read_guards)))
    return dict(status='passed', pioClockCycleNs=CYCLE_NS,
                simulatedSwclkMHz=1000 / (4 * CYCLE_NS), scenarios=evidence)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('header', type=Path)
    cli.add_argument('--out', type=Path)
    args = cli.parse_args()
    result = replay(args.header.read_text())
    formatted = json.dumps(result, indent=2) + '\n'
    if args.out:
        args.out.write_text(formatted)
    else:
        print(formatted, end='')


if __name__ == '__main__':
    main()
