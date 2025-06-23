# Smart Traffic Deadlock Detection & Resolution System

A fully functional **GUI-based traffic management simulator** in Python that visualizes and resolves **deadlocks** using **Resource Allocation Graphs (RAG)** and multithreading. 
This project demonstrates key concepts of Operating Systems like **deadlock detection, resource allocation, cycle detection**, and **thread synchronization** — all in real time with intuitive graphics and charts.

## Features

 Live GUI Traffic Intersection  
 Vehicles as Threads simulating Processes  
 Quadrants as Critical Resources  
 Resource Allocation Graph (RAG) Visualization  
 Real-time Deadlock Detection  
 Automatic Deadlock Resolution  
 Deadlock History Log  
 Live Statistical Chart:  
 &emsp; Total Vehicles Added  
 &emsp; Active Vehicles  
 &emsp; Deadlocks Resolved  
 Add Multiple Vehicles at Once  
 Reset/Replay Simulation

##  Demo

![Real-Time Traffic Deadlock Monitoring](https://github.com/user-attachments/assets/3e560b70-b878-4b53-a06c-84646a749f52)
> *Illustration: Real-time RAG and traffic simulation interface*


##  Project Structure
[

traffic_deadlock_system.py   # Main project file with all classes
README.md                    # This file
requirements.txt             # Optional: Dependencies list

]



## How to Run

### 1. Requirements

- Python 3.7+
- tkinter (pre-installed with Python)
- networkx
- matplotlib

### 2. Installation

```bash
pip install networkx matplotlib
```

### 3. Run

```bash
python traffic_deadlock_system.py
```

---

##  Controls

- **Add Vehicle**: Launch a car from a direction (N/S/E/W).
- **Add Multiple Vehicles**: Choose count + direction → spawns all at once.
- **Pause/Resume All**: Freeze/resume traffic flow manually.
- **Reset**: Stops everything and resets GUI + stats.
- **Show RAG**: View the live graph of process-resource relationships.
- **Reset Chart and Counters**: Reset statistics to zero.
  

##  Concepts Used

- Threading and Race Conditions
- Deadlock and Cycle Detection
- Resource Allocation Graphs
- Event Handling in GUIs
- Tkinter GUI Programming
- Matplotlib for Live Plotting
- Synchronized Data Structures



##  Live Stats Graph

A real-time matplotlib chart shows:

- 🟦 Total Vehicles Added
- 🟩 Currently Active Vehicles
- 🟥 Deadlocks Resolved

These are tracked and plotted at 1.5s intervals.


##  RAG (Resource Allocation Graph)

- Vehicles → waiting edge → quadrant (resource)
- Quadrant → held edge → vehicle (holder)
- RAG cycles trigger **deadlock detection** and resolution logic.

##  Ideal For

- OS Lab Projects
- Academic Demos
- Simulating Concurrency Problems
- Interviews/Assessments involving Deadlocks
- Visual Understanding of Threads and Resource Management


##  Author

> Deepanshu  (2025)

Inspired by real-world traffic systems and core Operating System principles.
