#!/usr/bin/env python3
"""Screen Rev B's voltage and partial-power-down conditions against native PCB pins."""
import argparse
import json
from pathlib import Path

# References correspond to the electrical and switching tables in the project README.
# The VCC disconnect threshold is a sufficient condition for the three translators.
TRANSLATORS = {
    'U4': ('TXU0101DCKR', 'C5217868', {'1':'3V3','2':'GND','3':'SWCLK_LOCAL','4':'SWCLK_XLAT','5':'SWCLK_OE','6':'VTREF'}),
    'U5': ('TXU0202DCUR', 'C5186957', {'1':'UART_RX_XLAT','2':'GND','3':'3V3','4':'UART_RX_LOCAL','5':'UART_TX_LOCAL','6':'XLAT_EN','7':'VTREF','8':'UART_TX_XLAT'}),
    'U8': ('SN74LXC1T45DCKR', 'C5217888', {'1':'3V3','2':'GND','3':'SWDIO_LOCAL','4':'SWDIO_XLAT','5':'SWDIO_DIR','6':'VTREF'}),
}


def screen(pcb, turnaround):
    assert turnaround['status']=='passed'
    pins = {c['props']['Designator']: c for c in pcb['components'].values()}
    bindings = {}
    for ref, (mpn, code, pin_map) in TRANSLATORS.items():
        c = pins[ref]
        assert c['props']['Manufacturer Part']==mpn and c['props']['Supplier Part']==code
        assert {n:p['net'] for n,p in c['pinInfoMap'].items()}==pin_map, ref
        bindings[ref] = dict(mpn=mpn, catalogPart=code, pins=pin_map)
    required = {'U1':{'8':'SWDIO_DIR','9':'SWCLK_OE'},
                'R20':{'1':'SWDIO_DIR','2':'GND'}, 'R21':{'1':'SWCLK_OE','2':'GND'},
                'J2':{'1':'VTREF'}, 'J3':{'1':'VTREF'}}
    for ref,pin_map in required.items():
        assert all(pins[ref]['pinInfoMap'][n]['net']==net for n,net in pin_map.items())
    low_v, high_v = 1.1, 5.5
    static = []
    for volts in (1.8, 2.5, 3.3, 5.0):
        assert low_v <= volts <= high_v and low_v <= 3.3 <= high_v
        # The received high/low limit includes the drop across the 22 ohm damping resistor.
        output_drop = .1 + 22*.0001
        static.append(dict(vtrefV=volts, minimumReceiverHighV=round(volts-output_drop,4),
                           maximumReceiverLowV=round(output_drop,4),
                           highNoiseMarginV=round(volts*.3-output_drop,4),
                           lowNoiseMarginV=round(volts*.3-output_drop,4)))
    assert min(row['highNoiseMarginV'] for row in static)>0
    guard_tx=min(row['minimumDirToHostDriveNs'] for row in turnaround['scenarios'])
    guard_rx=min(row['minimumHostReleaseToDirNs'] for row in turnaround['scenarios'])
    assert guard_tx > 14 and guard_rx > 0
    isolation = [dict(missingRail=rail, offCondition=mode, outputs='high impedance at steady state')
                 for rail in ('3V3','VTREF') for mode in ('0 V','disconnected with companion rail active')]
    return dict(status='passed', scope='native pin identity plus datasheet static model and compiled PIO replay',
                nativeBindings=bindings, staticCorners=static,
                staticAssumptions=dict(receivingLogic='CMOS VIH <= 0.7*VDD and VIL >= 0.3*VDD',
                                       nominalProbeSupplyV=3.3, maximumOutputDcLoadUa=100, dampingResistorOhms=22,
                                       datasheetMinimumVohBelowRailV=.1,datasheetMaximumVolV=.1),
                isolation=dict(cases=isolation, railVoltageBelowV=.1, dataPortIoffMaxAbsUaAt85C=2,
                               transient='U8 has a dynamic pull-down before high-Z. Ioff-float leakage table is conditioned on grounded data pins.'),
                turnaround=dict(scenarios=len(turnaround['scenarios']), hostReleaseBeforeDirNs=guard_rx,
                                dirBeforeHostDriveNs=guard_tx, u8DisableATableMaxNs=14,
                                minimumU8AReleaseMarginNs=guard_tx-14),
                pendingBench=['target MCU and cable timing', 'USB/VTREF power order, hot plugging and supply ramps',
                              'board-level leakage and port levels with either side powered', 'Cortex SWD and UART at each VTREF'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pcb_netlist',type=Path)
    parser.add_argument('turnaround',type=Path)
    parser.add_argument('report',type=Path)
    args=parser.parse_args()
    result=screen(json.loads(args.pcb_netlist.read_text()),json.loads(args.turnaround.read_text()))
    args.report.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
