import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import threading
import queue
import time
import networkx as nx
import datetime
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

# --- Resource class representing intersection quadrants ---
class Resource:
    def __init__(self, name):
        self.name = name
        self.lock = threading.Lock()
        self.holder = None

    def acquire(self, vehicle_name):
        acquired = self.lock.acquire(blocking=False)
        if acquired:
            self.holder = vehicle_name
        return acquired

    def release(self, vehicle_name=None):
        if self.holder == vehicle_name or vehicle_name is None:
            if self.lock.locked():
                self.lock.release()
            self.holder = None


# --- Vehicle thread simulating a vehicle moving through intersection ---
class Vehicle(threading.Thread):
    _id_counter = 1
    _id_lock = threading.Lock()

    def __init__(self, direction, resources, status_queue, stop_event):
        super().__init__()
        with Vehicle._id_lock:
            self.name = f"V{Vehicle._id_counter}"
            Vehicle._id_counter += 1
        self.direction = direction
        self.resources = resources
        self.status_queue = status_queue
        self.stop_event = stop_event
        self.acquired = []
        self.waiting_for = None
        self.position = 0
        self.moving = True
        self.daemon = True

        # Define resource order to acquire based on direction (traffic logic)
        if direction == 'N':
            self.resource_order = [1, 2]  # Q1 then Q2
        elif direction == 'E':
            self.resource_order = [2, 3]  # Q2 then Q3
        elif direction == 'S':
            self.resource_order = [3, 4]  # Q3 then Q4
        elif direction == 'W':
            self.resource_order = [4, 1]  # Q4 then Q1
        else:
            self.resource_order = []

    def run(self):
        try:
            for idx, res_num in enumerate(self.resource_order):
                self.waiting_for = res_num
                self.moving = False
                self.send_status()

                # Wait until resource is acquired or stop event
                while not self.stop_event.is_set():
                    acquired = self.resources[res_num].acquire(self.name)
                    if acquired:
                        self.acquired.append(f"Q{res_num}")
                        self.waiting_for = None
                        self.moving = True
                        self.send_status()
                        break
                    time.sleep(0.1)

                if self.stop_event.is_set():
                    break

                # Simulate moving closer to intersection per acquired resource
                for step in range(5):
                    if self.stop_event.is_set():
                        break
                    self.position = idx * 5 + step
                    self.send_status()
                    time.sleep(0.3)

            # Simulate crossing intersection
            for step in range(5, 10):
                if self.stop_event.is_set():
                    break
                self.position = len(self.resource_order)*5 + (step - 5)
                self.send_status()
                time.sleep(0.3)

        finally:
            # Release all resources on finish or stop
            for r_name in self.acquired:
                res_num = int(r_name[1:])
                self.resources[res_num].release(self.name)
            self.acquired.clear()
            self.waiting_for = None
            self.moving = False
            self.send_status(final=True)

    def send_status(self, final=False):
        status = {
            'vehicle': self.name,
            'direction': self.direction,
            'waiting_for': self.waiting_for,
            'acquired': self.acquired.copy(),
            'position': self.position,
            'moving': self.moving,
            'final': final,
        }
        self.status_queue.put(status)


# --- Main traffic system managing vehicles and deadlocks ---
class TrafficSystem:
    def __init__(self, status_queue):
        # Intersection quadrants
        self.resources = {
            1: Resource("Q1"),
            2: Resource("Q2"),
            3: Resource("Q3"),
            4: Resource("Q4"),
        }
        self.vehicles = {}
        self.status_queue = status_queue
        self.vehicle_lock = threading.Lock()
        self.total_vehicles_added = 0
        self.total_deadlocks_resolved = 0

    def add_vehicle(self, direction):
        stop_event = threading.Event()
        vehicle = Vehicle(direction, self.resources, self.status_queue, stop_event)
        with self.vehicle_lock:
            self.vehicles[vehicle.name] = {
                'thread': vehicle,
                'direction': direction,
                'waiting_for': None,
                'acquired': [],
                'position': 0,
                'moving': True,
                'stop_event': stop_event,
            }
            self.total_vehicles_added += 1
        vehicle.start()

    def reset(self):
        with self.vehicle_lock:
            for v_info in list(self.vehicles.values()):
                v_info['stop_event'].set()
                v_info['thread'].join(timeout=1)
            self.vehicles.clear()
            self.total_vehicles_added = 0
            self.total_deadlocks_resolved = 0
        for r in self.resources.values():
            r.release()

    def update_vehicle_status(self, status):
        vehicle_name = status['vehicle']
        with self.vehicle_lock:
            if status.get('final'):
                if vehicle_name in self.vehicles:
                    del self.vehicles[vehicle_name]
            else:
                if vehicle_name in self.vehicles:
                    self.vehicles[vehicle_name].update({
                        'waiting_for': status['waiting_for'],
                        'acquired': status['acquired'],
                        'position': status['position'],
                        'moving': status['moving'],
                    })

    def get_vehicle_states(self):
        with self.vehicle_lock:
            return dict(self.vehicles)

    def detect_deadlock(self):
        G = nx.DiGraph()
        with self.vehicle_lock:
            for v_name, info in self.vehicles.items():
                waiting = info['waiting_for']
                acquired = info['acquired']
                if waiting:
                    G.add_edge(v_name, f"Q{waiting}")
                for r_name in acquired:
                    G.add_edge(f"Q{int(r_name[1:])}", v_name)
            try:
                cycle = nx.find_cycle(G)
                vehicles_involved = set()
                resources_involved = set()
                for u, v in cycle:
                    if u.startswith("V"):
                        vehicles_involved.add(u)
                    if v.startswith("V"):
                        vehicles_involved.add(v)
                    if u.startswith("Q"):
                        resources_involved.add(u)
                    if v.startswith("Q"):
                        resources_involved.add(v)
                return list(vehicles_involved), list(resources_involved), G
            except nx.NetworkXNoCycle:
                return None, None, None

    def resolve_deadlock(self, vehicles_involved):
        with self.vehicle_lock:
            if not vehicles_involved:
                return None
            # Choose vehicle with lowest ID to stop
            vehicle_to_kill = sorted(vehicles_involved)[0]
            if vehicle_to_kill in self.vehicles:
                info = self.vehicles[vehicle_to_kill]
                info['stop_event'].set()
                for r_name in info['acquired']:
                    res_num = int(r_name[1:])
                    self.resources[res_num].release(vehicle_to_kill)
                del self.vehicles[vehicle_to_kill]
                self.total_deadlocks_resolved += 1
            return vehicle_to_kill


# --- GUI class ---
class TrafficGUI:
    def __init__(self, root):
        self.root = root
        root.title("Traffic Deadlock Detection Simulator with Live RAG")
        root.geometry("1150x760")

        self.status_queue = queue.Queue()
        self.system = TrafficSystem(self.status_queue)

        self.deadlock_history = []  # (timestamp, vehicles, resources, graph)

        self.deadlock_highlight = {'vehicles': set(), 'resources': set()}

        self.start_time = time.time()

        self.time_points = []
        self.vehicles_added_points = []
        self.active_vehicles_points = []
        self.deadlocks_points = []

        self.setup_widgets()
        self.root.after(100, self.process_queue)
        self.root.after(1500, self.update_plot)  # update plot every 1.5 seconds

    def setup_widgets(self):
        # Control panel on left
        control_frame = ttk.Frame(self.root)
        control_frame.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)

        ttk.Label(control_frame, text="Add Vehicles (Single)").pack(pady=5)
        directions = [('North', 'N'), ('West', 'W'), ('South', 'S'), ('East', 'E')]
        # Fix lambda scoping with default argument val=...
        for dname, dval in directions:
            ttk.Button(control_frame, text=f"Add {dname} Vehicle",
                       command=lambda val=dval: self.add_vehicle(val)).pack(fill='x', pady=3)

        ttk.Separator(control_frame).pack(fill='x', pady=10)

        # Widgets for adding multiple vehicles
        ttk.Label(control_frame, text="Add Multiple Vehicles").pack(pady=5)

        multi_add_frame = ttk.Frame(control_frame)
        multi_add_frame.pack(fill='x', pady=5)

        ttk.Label(multi_add_frame, text="Direction:").grid(row=0, column=0, sticky='w')
        self.multidir_var = tk.StringVar(value='N')
        dir_choices = ['N', 'W', 'S', 'E']
        self.dir_dropdown = ttk.Combobox(multi_add_frame, textvariable=self.multidir_var, values=dir_choices, state='readonly', width=5)
        self.dir_dropdown.grid(row=0, column=1, padx=5)

        ttk.Label(multi_add_frame, text="Count:").grid(row=1, column=0, sticky='w')
        self.count_var = tk.StringVar(value='1')
        self.count_entry = ttk.Entry(multi_add_frame, textvariable=self.count_var, width=7)
        self.count_entry.grid(row=1, column=1, padx=5)

        self.multi_add_btn = ttk.Button(multi_add_frame, text="Add Vehicles", command=self.add_multiple_vehicles)
        self.multi_add_btn.grid(row=2, column=0, columnspan=2, pady=6, sticky='ew')

        ttk.Separator(control_frame).pack(fill='x', pady=10)

        self.reset_btn = ttk.Button(control_frame, text="Reset System", command=self.reset_system)
        self.reset_btn.pack(fill='x', pady=5)

        ttk.Separator(control_frame).pack(fill='x', pady=10)

        deadlock_frame = ttk.Frame(control_frame)
        deadlock_frame.pack(fill='x', pady=5)
        ttk.Label(deadlock_frame, text="Deadlocks Resolved:").pack(side=tk.LEFT)
        self.deadlock_count_label = ttk.Label(deadlock_frame, text="0", foreground="red", font=("Arial", 14, "bold"))
        self.deadlock_count_label.pack(side=tk.LEFT, padx=5)

        ttk.Separator(control_frame).pack(fill='x', pady=10)

        ttk.Label(control_frame, text="Deadlock History").pack(pady=5)
        self.history_box = scrolledtext.ScrolledText(control_frame, width=35, height=15, state='disabled')
        self.history_box.pack(fill='both', pady=5)

        ttk.Separator(control_frame).pack(fill='x', pady=10)

        # Reset Chart and RAG button
        self.reset_chart_btn = ttk.Button(control_frame, text="Reset Chart and Counters", command=self.reset_chart)
        self.reset_chart_btn.pack(fill='x', pady=5)

        # Status label below all controls
        self.status_label = ttk.Label(control_frame, text="System Ready", foreground="green")
        self.status_label.pack(pady=10)

        # Right frame for canvas and rag plot side by side
        right_frame = ttk.Frame(self.root)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Top canvas for traffic intersection
        self.canvas = tk.Canvas(right_frame, width=700, height=350, bg='white')
        self.canvas.pack(side=tk.TOP, fill=tk.BOTH, expand=False, pady=(0,10))

        self.draw_intersection()

        # Bottom frame for matplotlib plots (RAG and statistics)
        plot_frame = ttk.Frame(right_frame)
        plot_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # Left - live RAG graph
        self.fig_rag, self.ax_rag = plt.subplots(figsize=(5, 4))
        self.ax_rag.set_title("Resource Allocation Graph (RAG)")
        self.ax_rag.axis('off')  # Hide axes for graph visualization

        self.canvas_rag = FigureCanvasTkAgg(self.fig_rag, master=plot_frame)
        self.canvas_rag.draw()
        self.canvas_rag.get_tk_widget().pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0,5))

        # Right - live stats graph
        self.fig_stats, self.ax_stats = plt.subplots(figsize=(5, 4))
        self.ax_stats.set_title("Traffic Stats Over Time")
        self.ax_stats.set_xlabel("Time (s)")
        self.ax_stats.set_ylabel("Count")
        self.ax_stats.grid(True)
        self.line_vehicles_added, = self.ax_stats.plot([], [], label='Vehicles Added', color='blue')
        self.line_active_vehicles, = self.ax_stats.plot([], [], label='Active Vehicles', color='green')
        self.line_deadlocks, = self.ax_stats.plot([], [], label='Deadlocks Resolved', color='red')
        self.ax_stats.legend()

        self.canvas_stats = FigureCanvasTkAgg(self.fig_stats, master=plot_frame)
        self.canvas_stats.draw()
        self.canvas_stats.get_tk_widget().pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5,0))

    def draw_intersection(self):
        c = self.canvas
        c.delete("all")
        w, h = 700, 350
        center_x, center_y = w // 2, h // 2

        # Draw intersection roads
        road_width = 140
        c.create_rectangle(center_x - road_width//2, 0, center_x + road_width//2, h, fill="#888888")  # vertical road
        c.create_rectangle(0, center_y - road_width//2, w, center_y + road_width//2, fill="#888888")  # horizontal road

        # Draw quadrants as rectangles
        quad_size = 70
        # Q1 (top-right)
        c.create_rectangle(center_x, center_y - quad_size, center_x + quad_size, center_y, fill="#ccddcc", tags="Q1")
        # Q2 (top-left)
        c.create_rectangle(center_x - quad_size, center_y - quad_size, center_x, center_y, fill="#ccddcc", tags="Q2")
        # Q3 (bottom-left)
        c.create_rectangle(center_x - quad_size, center_y, center_x, center_y + quad_size, fill="#ccddcc", tags="Q3")
        # Q4 (bottom-right)
        c.create_rectangle(center_x, center_y, center_x + quad_size, center_y + quad_size, fill="#ccddcc", tags="Q4")

        # Draw quadrant labels
        for i, (qx, qy) in enumerate([
            (center_x + quad_size // 2, center_y - quad_size // 2),
            (center_x - quad_size // 2, center_y - quad_size // 2),
            (center_x - quad_size // 2, center_y + quad_size // 2),
            (center_x + quad_size // 2, center_y + quad_size // 2),
        ], start=1):
            c.create_text(qx, qy, text=f"Q{i}", font=("Arial", 16, "bold"))

    def add_vehicle(self, direction):
        self.system.add_vehicle(direction)
        self.status_label_update(f"Added vehicle from {direction}", "blue")

    def add_multiple_vehicles(self):
        try:
            count = int(self.count_var.get())
            if count <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Input error", "Please enter a positive integer for count.")
            return

        direction = self.multidir_var.get()
        for _ in range(count):
            self.system.add_vehicle(direction)
        self.status_label_update(f"Added {count} vehicles from {direction}", "blue")

    def reset_system(self):
        self.system.reset()
        self.deadlock_highlight = {'vehicles': set(), 'resources': set()}
        self.deadlock_history.clear()
        self.history_box.config(state='normal')
        self.history_box.delete(1.0, tk.END)
        self.history_box.config(state='disabled')
        self.status_label_update("System Reset", "green")
        self.time_points.clear()
        self.vehicles_added_points.clear()
        self.active_vehicles_points.clear()
        self.deadlocks_points.clear()
        self.start_time = time.time()
        self.draw_intersection()
        self.reset_chart()

    def reset_chart(self):
        self.time_points.clear()
        self.vehicles_added_points.clear()
        self.active_vehicles_points.clear()
        self.deadlocks_points.clear()
        self.system.total_vehicles_added = 0
        self.system.total_deadlocks_resolved = 0
        self.update_deadlock_label()

        # Reset stats plot lines
        self.ax_stats.cla()
        self.ax_stats.set_title("Traffic Stats Over Time")
        self.ax_stats.set_xlabel("Time (s)")
        self.ax_stats.set_ylabel("Count")
        self.ax_stats.grid(True)
        self.line_vehicles_added, = self.ax_stats.plot([], [], label='Vehicles Added', color='blue')
        self.line_active_vehicles, = self.ax_stats.plot([], [], label='Active Vehicles', color='green')
        self.line_deadlocks, = self.ax_stats.plot([], [], label='Deadlocks Resolved', color='red')
        self.ax_stats.legend()
        self.canvas_stats.draw()

        # Clear RAG plot
        self.ax_rag.cla()
        self.ax_rag.set_title("Resource Allocation Graph (RAG)")
        self.ax_rag.axis('off')
        self.canvas_rag.draw()

    def status_label_update(self, text, color):
        self.status_label.config(text=text, foreground=color)

    def process_queue(self):
        # Process status updates from vehicles
        try:
            while True:
                status = self.status_queue.get_nowait()
                self.system.update_vehicle_status(status)
        except queue.Empty:
            pass

        # Detect deadlock
        vehicles_in_dl, resources_in_dl, graph = self.system.detect_deadlock()

        if vehicles_in_dl:
            self.deadlock_highlight['vehicles'] = set(vehicles_in_dl)
            self.deadlock_highlight['resources'] = set(resources_in_dl)
            self.status_label_update("Deadlock detected!", "red")
            # Resolve deadlock and log
            killed = self.system.resolve_deadlock(vehicles_in_dl)
            if killed:
                now = datetime.datetime.now().strftime("%H:%M:%S")
                log_entry = f"{now}: Deadlock resolved by stopping {killed}\n"
                self.deadlock_history.append(log_entry)
                self.history_box.config(state='normal')
                self.history_box.insert(tk.END, log_entry)
                self.history_box.yview_moveto(1)
                self.history_box.config(state='disabled')
                self.update_deadlock_label()
        else:
            self.deadlock_highlight = {'vehicles': set(), 'resources': set()}
            self.status_label_update("No deadlock", "green")

        self.draw_all()
        self.root.after(100, self.process_queue)

    def draw_all(self):
        self.draw_intersection()
        vehicles = self.system.get_vehicle_states()
        center_x, center_y = 700 // 2, 350 // 2

        # Draw vehicles
        for vname, vinfo in vehicles.items():
            pos = self.get_vehicle_position(vinfo['direction'], vinfo['position'], center_x, center_y)
            color = 'green' if vinfo['moving'] else 'orange'
            if vname in self.deadlock_highlight['vehicles']:
                color = 'red'
            self.canvas.create_oval(pos[0]-15, pos[1]-15, pos[0]+15, pos[1]+15, fill=color, outline="black")
            self.canvas.create_text(pos[0], pos[1], text=vname, fill='white', font=("Arial", 10, "bold"))

        # Highlight locked resources
        for rnum, resource in self.system.resources.items():
            tag = f"Q{rnum}"
            color = "#ccddcc"
            if tag in self.deadlock_highlight['resources']:
                color = "red"
            self.canvas.itemconfig(tag, fill=color)

    def get_vehicle_position(self, direction, step, center_x, center_y):
        offset = 40
        # Vehicles start away and move toward intersection center per step
        if direction == 'N':
            # Move down toward center
            return (center_x, center_y - 150 + step * offset)
        elif direction == 'S':
            # Move up toward center
            return (center_x, center_y + 150 - step * offset)
        elif direction == 'W':
            # Move right toward center
            return (center_x - 150 + step * offset, center_y)
        elif direction == 'E':
            # Move left toward center
            return (center_x + 150 - step * offset, center_y)
        else:
            return (center_x, center_y)

    def update_deadlock_label(self):
        self.deadlock_count_label.config(text=str(self.system.total_deadlocks_resolved))

    def update_plot(self):
        elapsed = time.time() - self.start_time
        self.time_points.append(elapsed)
        # Vehicles added and active vehicles
        self.vehicles_added_points.append(self.system.total_vehicles_added)
        active_vehicles = len(self.system.get_vehicle_states())
        self.active_vehicles_points.append(active_vehicles)
        self.deadlocks_points.append(self.system.total_deadlocks_resolved)

        # Update lines in stats graph
        self.line_vehicles_added.set_data(self.time_points, self.vehicles_added_points)
        self.line_active_vehicles.set_data(self.time_points, self.active_vehicles_points)
        self.line_deadlocks.set_data(self.time_points, self.deadlocks_points)

        # Rescale axes for stats graph
        self.ax_stats.relim()
        self.ax_stats.autoscale_view()

        self.canvas_stats.draw()

        # Update RAG graph
        self.draw_rag()

        self.root.after(1500, self.update_plot)  # schedule next update in 1.5s

    def create_rag(self):
        G = nx.DiGraph()
        with self.system.vehicle_lock:
            for v_name, info in self.system.vehicles.items():
                waiting = info['waiting_for']
                acquired = info['acquired']
                if waiting:
                    G.add_edge(v_name, f"Q{waiting}")  # Vehicle waiting for resource
                for r_name in acquired:
                    G.add_edge(f"Q{int(r_name[1:])}", v_name)  # Resource held by vehicle
        return G

    def draw_rag(self):
        G = self.create_rag()
        self.ax_rag.cla()
        self.ax_rag.set_title("Resource Allocation Graph (RAG)")
        self.ax_rag.axis('off')

        if len(G.nodes) > 0:
            try:
                pos = nx.spring_layout(G, seed=42)  # stable layout
                nx.draw_networkx_nodes(G, pos, ax=self.ax_rag, node_size=1200,
                                       node_color=['lightblue' if n.startswith('V') else 'orange' for n in G.nodes])
                nx.draw_networkx_labels(G, pos, ax=self.ax_rag, font_size=10, font_weight='bold')
                nx.draw_networkx_edges(G, pos, ax=self.ax_rag, arrows=True, arrowstyle='-|>', arrowsize=15)
            except Exception as ex:
                # In case layout fails, skip drawing
                print(f"RAG draw error: {ex}")

        self.canvas_rag.draw()


def main():
    root = tk.Tk()
    gui = TrafficGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()

