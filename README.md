<p align="center">
  <img src="Image/ReadMe.jpg" alt="PrimoGems project logo" width="420">
</p>

<h1 align="center">PRIMOGEMS</h1>

<p align="center">
  <strong>“Humanity excels at living in the present, but too often, we forget the past and neglect the future.”</strong>
  <br>
  — Mavukia
</p>

<p align="center">
  A CPU scheduling simulator for PT 101 — Platform Technologies
</p>

## About

PrimoGems is a desktop application that demonstrates how operating systems schedule processes on a CPU. Enter a process set, run several scheduling algorithms on the same input, and inspect their execution timelines, Round Robin queue behavior, and performance metrics.

The project was created as a PT 101 final project (Topic 2) at Batangas State University.

## Features

- Simulates **First Come, First Served (FCFS)**, **Shortest Job First (SJF)**, **Shortest Remaining Time First (SRTF)**, and **Round Robin (RR)**.
- Add, update, and remove processes, or load sample and random process sets.
- View an animated Gantt chart, including CPU idle periods.
- Inspect Round Robin time slices, remaining burst times, and ready-queue contents.
- Compare algorithm metrics for the same process set.
- Review, reopen, edit, and delete completed runs from the current app session.
- Find scheduling explanations on the About page.

## Scheduling Metrics

For each process:

| Metric | Meaning | Formula |
| --- | --- | --- |
| AT | Arrival Time | Input value |
| BT | Burst Time | Input value |
| CT | Completion Time | Time the process finishes |
| TAT | Turnaround Time | `CT - AT` |
| WT | Waiting Time | `TAT - BT` |
| RT | Response Time | `First Start Time - AT` |

PrimoGems reports average turnaround, waiting, and response times. FCFS, SJF, and SRTF resolve ties by arrival time and then input order. Round Robin lets you choose which process is re-queued first when another process arrives exactly as a time quantum expires.

## Requirements

- Python 3
- Tkinter (usually included with Python)
- Optional for the animated banner and About-page emote: OpenCV and Pillow

The scheduling simulator works without the optional video packages. On Linux, install Tkinter through your system package manager if it is not already available (for example, `sudo apt install python3-tk` on Debian/Ubuntu).

## Run

From the project directory:

```powershell
python PrimoGems.py
```

To enable the optional video and animated emote:

```powershell
python -m pip install opencv-python pillow
```

The app looks for `BgVideo.mp4` in the `video/` folder. If the banner does not play, run the diagnostic:

```powershell
python PrimoGems.py --video-check
```

## Run the Tests

Run the built-in scheduling self-tests with either command:

```powershell
python PrimoGems.py --test
```

```powershell
python scheduler.py
```

## Project Structure

```text
PrimoGems/
├── PrimoGems.py          # Tkinter desktop interface
├── scheduler.py          # Scheduling algorithms, validation, and self-tests
├── README.md
├── Image/
│   ├── PTicon.png        # Application window icon
│   └── ReadMe.jpg        # README header image
└── video/
    ├── BgVideo.mp4       # Optional animated banner
    └── Emote.webm        # Optional About-page emote
```

## Project Team

- Andrei Balolong
- Princess Panganiban
- April Gutierrez
- Ethan Bonado
