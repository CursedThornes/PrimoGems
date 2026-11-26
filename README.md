# PrimoGems

A CPU scheduling simulator for Platform Technologies (PT 101), covering FCFS, SJF, SRTF, and Round Robin.

## Features
- Interactive process input
- FCFS, SJF, SRTF, and Round Robin calculations
- Gantt chart and Round Robin trace
- Algorithm comparison
- Session run history
- Animated banner and About-page emote
- External learning resources

## Scheduling Formulas
- CT = Completion Time
- TAT = CT - AT
- WT = TAT - BT
- RT = First Start Time - AT

## Requirements
- Python 3.10 or newer
- Tkinter
- Optional: OpenCV and Pillow for the banner/emote

## Installation
python -m venv .venv
.venv\Scripts\activate
python -m pip install opencv-python pillow

## Run
python PrimoGems.py

## Test
python PrimoGems.py --test
python scheduler.py

## Video Diagnostic
python PrimoGems.py --video-check

## Project Structure
- PrimoGems.py — Tkinter interface
- scheduler.py — scheduling algorithms and validation
- video/ — banner and emote videos
- Image/ — application icon
