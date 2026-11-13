#!/usr/bin/env python3
"""Collect this optimization's transport-only runs, without changing them."""
import argparse
import csv
import json
import re
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('runs', type=Path)
parser.add_argument('lanes', nargs='+')
parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parent)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
measurements = []
phases = []
for name in args.lanes:
    lane = args.runs / name
    profile = []
    if (lane / 'profile.jsonl').exists():
        for line in (lane / 'profile.jsonl').read_text().splitlines():
            try:
                profile.append(json.loads(line))
            except json.JSONDecodeError:
                break  # A live writer may not have finished its last line.
    timing = {}
    signal = None
    if (lane / 'time.txt').exists():
        time_text = (lane / 'time.txt').read_text()
        match = re.search(r'Command terminated by signal (\d+)', time_text)
        signal = int(match.group(1)) if match else None
        for line in time_text.splitlines():
            if ': ' in line:
                key, value = line.strip().rsplit(': ', 1)
                timing[key] = value
    duration = timing.get('Elapsed (wall clock) time (h:mm:ss or m:ss)', '')
    seconds = ''
    if duration:
        seconds = 0.0
        for component in duration.split(':'):
            seconds = seconds * 60 + float(component)
        seconds = round(seconds, 6)
    rss = timing.get('Maximum resident set size (kbytes)', '')
    exit_code = timing.get('Exit status', '')
    # GNU time can print "Exit status: 0" after a fatal signal. The signal
    # line is authoritative; don't classify a completed export as a clean run.
    if signal is not None:
        exit_code = str(128 + signal)
    completed = exit_code == '0' and profile and profile[-1]['phase'] == 'generation' and profile[-1]['event'] == 'end'
    stopped = (lane / 'stopped.json').exists()
    row = dict(lane=name, scale=re.search(r'(\d+)$', name).group(1),
               status='stopped' if stopped else ('completed' if completed else ('failed' if signal or exit_code not in ('', '0') else 'incomplete')),
               wall_s=seconds, user_s=timing.get('User time (seconds)', ''),
               system_s=timing.get('System time (seconds)', ''),
               peak_rss_kib=rss, peak_rss_gib=float(rss) / 1048576 if rss else '',
               exit_code=exit_code,
               last_phase=profile[-1]['phase'] if profile else '',
               last_event=profile[-1]['event'] if profile else '')
    measurements.append(row)
    for event in profile:
        if event['event'] != 'end':
            continue
        if event['parent_call_id'] != 1 and not event['phase'].startswith('attribution.'):
            continue
        phases.append(dict(lane=name, phase=event['phase'],
                           inclusive_s=event['inclusive_s'],
                           rss_end_kib=event['rss_kib'], hwm_kib=event['hwm_kib'],
                           counters=json.dumps(event['counters'], sort_keys=True)))
for filename, rows in [('measurements.csv', measurements), ('phases.csv', phases)]:
    if rows:
        with (args.output / filename).open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
