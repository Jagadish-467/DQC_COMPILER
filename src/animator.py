import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from matplotlib.patches import FancyArrowPatch

def animate_execution(history: list, output_filename: str = 'execution_trace.gif'):
    """
    Renders a dynamic Matplotlib animation of the compiler routing logical qubits 
    across the physical QPUs, demonstrating deadlock avoidance visually.
    """
    print(f"   -> Rendering execution animation ({len(history)} frames)...")
    fig, ax = plt.subplots(figsize=(8, 8))
    fig.patch.set_facecolor('#0d0f1a')
    ax.set_facecolor('#0d0f1a')
    
    # Define a 2x2 Macro-Topology Grid for the 4 QPUs
    qpu_positions = {
        0: (0.25, 0.75), 1: (0.75, 0.75),
        2: (0.25, 0.25), 3: (0.75, 0.25)
    }
    
    circles = {}
    texts = {}
    
    # Initialize UI elements
    for qpu_id, pos in qpu_positions.items():
        circle = plt.Circle(pos, 0.18, color='#1e293b', ec='#4facfe', lw=2)
        ax.add_patch(circle)
        circles[qpu_id] = circle
        txt = ax.text(pos[0], pos[1], f"QPU {qpu_id}\n0%", ha='center', va='center', fontsize=12, fontweight='bold', color='#e0e5ec')
        texts[qpu_id] = txt
        
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')
    title = ax.set_title("Topology-Aware Compiler Routing - Cycle 0", fontsize=16, color='#e0e5ec')
    
    arrows = []
    
    def update(frame):
        state = history[frame]
        cycle = state['cycle']
        title.set_text(f"Topology-Aware Routing - Cycle {cycle}")
        
        # Clear previous frame's TeleData arrows
        for arrow in arrows:
            arrow.remove()
        arrows.clear()
        
        # Update capacities (Shift color from Green -> Red as density approaches 1.0)
        for qpu_id, density in state['capacities'].items():
            
            # If saturated (>85%), make it flash explicitly
            if density >= 0.85:
                circles[qpu_id].set_edgecolor('#ff4757')
                circles[qpu_id].set_linewidth(4)
                circles[qpu_id].set_facecolor((1.0, 0.28, 0.34, 0.2)) # transparent red
            else:
                circles[qpu_id].set_edgecolor('#4facfe')
                circles[qpu_id].set_linewidth(2)
                circles[qpu_id].set_facecolor('#1e293b')
                
            texts[qpu_id].set_text(f"QPU {qpu_id}\n{int(density*100)}%")
            
        # Draw TeleData primitive routing arrows
        for teleport in state['teleports']:
            q_id, src, dst = teleport
            src_pos = qpu_positions[src]
            dst_pos = qpu_positions[dst]
            
            # Draw curved arrow indicating network routing
            arrow = FancyArrowPatch(src_pos, dst_pos, 
                                    connectionstyle="arc3,rad=.2", 
                                    arrowstyle="simple,head_width=15,head_length=15",
                                    color='#b084ff', lw=2, alpha=0.8)
            ax.add_patch(arrow)
            arrows.append(arrow)
            
            # Label the arrow with the logical qubit ID being moved
            mid_x = (src_pos[0] + dst_pos[0]) / 2
            mid_y = (src_pos[1] + dst_pos[1]) / 2 + 0.05
            txt = ax.text(mid_x, mid_y, f"Q{q_id}", color='#b084ff', fontweight='bold', ha='center', va='center')
            arrows.append(txt) # hack to let it be cleared next frame
            
        return list(circles.values()) + list(texts.values()) + arrows + [title]

    ani = animation.FuncAnimation(fig, update, frames=len(history), blit=False, interval=250)
    
    # Save as GIF using Pillow (No external ffmpeg required)
    ani.save(output_filename, writer='pillow')
    plt.close(fig)
    print(f"   -> Animation saved successfully to {output_filename}")
