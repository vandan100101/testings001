"""
Helmet Sanitizer - Relay Testing & Adjustment Tool
Separate testing interface for hardware debugging
"""

from flask import Flask, render_template, jsonify, request
import time
import threading

# --- Raspberry Pi 5 GPIO Setup ---
try:
    import gpiod
    RPI_AVAILABLE = True
    print("✅ gpiod Module Loaded - Running on Raspberry Pi 5")
except ImportError:
    RPI_AVAILABLE = False
    print("⚠️ gpiod Not Available - Running in Simulation Mode")

app = Flask(__name__)

# GPIO Pin Assignments
GPIO_PINS = {
    "uv": 18,        # GPIO18 - UV Light
    "brush": 23,     # GPIO23 - Brush Motor
    "scent1": 24,    # GPIO24 - Scent 1
    "scent2": 25,    # GPIO25 - Scent 2
    "scent3": 8,     # GPIO8  - Scent 3
    "pump": 7,       # GPIO7  - Soap Pump
    "pump2": 12,     # GPIO12 - Rinse Pump
    "blower": 16     # GPIO16 - Blower
}

gpio_chip = None
relay_lines = {}
relay_states = {name: False for name in GPIO_PINS.keys()}
cycle_running = False

# Initialize GPIO
if RPI_AVAILABLE:
    try:
        gpio_chip = gpiod.Chip('gpiochip4')
        
        for relay_name, pin in GPIO_PINS.items():
            line = gpio_chip.get_line(pin)
            line.request(consumer=f"test_{relay_name}", type=gpiod.LINE_REQ_DIR_OUT, default_vals=[0])
            relay_lines[relay_name] = line
            print(f"✅ GPIO Pin {pin} configured for {relay_name}")
        
        print(f"✅ All {len(relay_lines)} relay pins configured")
    except Exception as e:
        print(f"⚠️ GPIO Setup Error: {e}")
        RPI_AVAILABLE = False
        relay_lines = {}

# ========================================
# RELAY CONTROL FUNCTIONS
# ========================================

def set_relay(relay_name, state):
    """Turn relay ON (True/1) or OFF (False/0)."""
    if relay_name not in GPIO_PINS:
        return {"error": f"Unknown relay: {relay_name}"}
    
    state_bool = bool(state)
    relay_states[relay_name] = state_bool
    
    if not RPI_AVAILABLE or relay_name not in relay_lines:
        status = "ON" if state_bool else "OFF"
        print(f"💡 [SIMULATION] {relay_name.upper()}: {status}")
        return {"success": True, "simulated": True}
    
    try:
        relay_lines[relay_name].set_value(1 if state_bool else 0)
        status = "ON" if state_bool else "OFF"
        print(f"⚡ {relay_name.upper()}: {status}")
        return {"success": True, "simulated": False}
    except Exception as e:
        print(f"❌ Error controlling {relay_name}: {e}")
        return {"error": str(e)}


def all_relays_off():
    """Turn all relays OFF."""
    for relay_name in GPIO_PINS.keys():
        set_relay(relay_name, False)
    print("🔌 All relays OFF")


def run_full_cycle():
    """Run the complete 30-second sanitization cycle."""
    global cycle_running
    import random
    
    if cycle_running:
        print("⚠️ Cycle already running!")
        return
    
    cycle_running = True
    print("\n" + "="*60)
    print("🧼 STARTING FULL SANITIZATION CYCLE (30 seconds)")
    print("="*60)
    
    try:
        # Ensure all relays start OFF
        all_relays_off()
        time.sleep(0.5)
        
        # PHASE 1: UV Sterilization (0-10 seconds)
        print("\n📍 PHASE 1: UV Sterilization (0-10s)")
        set_relay("uv", True)
        time.sleep(10)
        
        # PHASE 2: Brush Cleaning (10-20 seconds)
        print("\n📍 PHASE 2: Brush Cleaning (10-20s)")
        set_relay("brush", True)  # UV still ON
        
        # Wait 5 seconds, then add soap
        time.sleep(5)
        print("   🧴 Adding soap...")
        set_relay("pump", True)  # Soap pump ON
        time.sleep(5)            # Soap runs for 5 seconds
        set_relay("pump", False) # Soap pump OFF
        
        # Turn off UV and Brush
        set_relay("uv", False)
        set_relay("brush", False)
        
        # PHASE 3: Rinse (20-25 seconds)
        print("\n📍 PHASE 3: Rinse (20-25s)")
        set_relay("pump2", True)  # Rinse pump ON
        time.sleep(5)
        set_relay("pump2", False) # Rinse pump OFF
        
        # PHASE 4: Dry & Scent (25-30 seconds)
        print("\n📍 PHASE 4: Dry & Scent (25-30s)")
        set_relay("blower", True)
        
        # Random scent selection
        scent = random.choice(["scent1", "scent2", "scent3"])
        print(f"   🌸 Activating {scent}...")
        set_relay(scent, True)
        
        time.sleep(5)
        
        # Turn everything OFF
        set_relay("blower", False)
        set_relay(scent, False)
        
        print("\n✅ SANITIZATION COMPLETE!")
        print("="*60 + "\n")
        
    except Exception as e:
        print(f"\n❌ Error during sanitization: {e}")
        print("🛑 Emergency shutdown - turning all relays OFF")
        all_relays_off()
    
    finally:
        all_relays_off()
        cycle_running = False


def run_custom_sequence(sequence):
    """
    Run a custom sequence of relay operations.
    
    sequence format: [
        {"relay": "uv", "state": true, "duration": 5},
        {"relay": "brush", "state": true, "duration": 10},
        ...
    ]
    """
    global cycle_running
    
    if cycle_running:
        return {"error": "Cycle already running"}
    
    cycle_running = True
    print("\n🔧 RUNNING CUSTOM SEQUENCE")
    
    try:
        all_relays_off()
        time.sleep(0.5)
        
        for step in sequence:
            relay = step.get("relay")
            state = step.get("state", False)
            duration = step.get("duration", 0)
            
            print(f"   {relay.upper()}: {'ON' if state else 'OFF'} for {duration}s")
            set_relay(relay, state)
            
            if duration > 0:
                time.sleep(duration)
        
        print("✅ Custom sequence complete\n")
        
    except Exception as e:
        print(f"❌ Error in custom sequence: {e}")
        all_relays_off()
    
    finally:
        all_relays_off()
        cycle_running = False

# ========================================
# WEB ROUTES
# ========================================

@app.route("/")
def index():
    """Main testing interface."""
    return render_template("relay_test.html", 
                         relays=GPIO_PINS,
                         rpi_available=RPI_AVAILABLE)


@app.route("/relay/<relay_name>/<int:state>", methods=["POST"])
def toggle_relay(relay_name, state):
    """Toggle individual relay ON/OFF."""
    result = set_relay(relay_name, state)
    return jsonify({
        "success": True,
        "relay": relay_name,
        "state": state,
        "current_states": relay_states,
        **result
    })


@app.route("/relay/<relay_name>/pulse/<int:duration>", methods=["POST"])
def pulse_relay(relay_name, duration):
    """Pulse a relay for X seconds."""
    def pulse():
        set_relay(relay_name, True)
        time.sleep(duration)
        set_relay(relay_name, False)
    
    threading.Thread(target=pulse, daemon=True).start()
    
    return jsonify({
        "success": True,
        "relay": relay_name,
        "duration": duration,
        "message": f"Pulsing {relay_name} for {duration} seconds"
    })


@app.route("/all_off", methods=["POST"])
def emergency_stop():
    """Turn all relays OFF immediately."""
    all_relays_off()
    return jsonify({
        "success": True,
        "message": "All relays turned OFF",
        "current_states": relay_states
    })


@app.route("/run_cycle", methods=["POST"])
def start_cycle():
    """Run the full 30-second cycle."""
    if cycle_running:
        return jsonify({"error": "Cycle already running"}), 400
    
    threading.Thread(target=run_full_cycle, daemon=True).start()
    
    return jsonify({
        "success": True,
        "message": "Full cycle started (30 seconds)",
        "duration": 30
    })


@app.route("/custom_sequence", methods=["POST"])
def custom_sequence():
    """Run a custom sequence."""
    data = request.get_json()
    sequence = data.get("sequence", [])
    
    if not sequence:
        return jsonify({"error": "No sequence provided"}), 400
    
    threading.Thread(target=run_custom_sequence, args=(sequence,), daemon=True).start()
    
    return jsonify({
        "success": True,
        "message": "Custom sequence started",
        "steps": len(sequence)
    })


@app.route("/status", methods=["GET"])
def get_status():
    """Get current relay states."""
    return jsonify({
        "relay_states": relay_states,
        "cycle_running": cycle_running,
        "rpi_available": RPI_AVAILABLE,
        "pins": GPIO_PINS
    })


@app.route("/test_sequence/<sequence_name>", methods=["POST"])
def test_sequence(sequence_name):
    """Pre-defined test sequences."""
    sequences = {
        "uv_only": [
            {"relay": "uv", "state": True, "duration": 10},
        ],
        "brush_only": [
            {"relay": "brush", "state": True, "duration": 10},
        ],
        "pump_test": [
            {"relay": "pump", "state": True, "duration": 3},
            {"relay": "pump", "state": False, "duration": 1},
            {"relay": "pump2", "state": True, "duration": 3},
        ],
        "scent_test": [
            {"relay": "scent1", "state": True, "duration": 2},
            {"relay": "scent1", "state": False, "duration": 1},
            {"relay": "scent2", "state": True, "duration": 2},
            {"relay": "scent2", "state": False, "duration": 1},
            {"relay": "scent3", "state": True, "duration": 2},
        ],
        "blower_test": [
            {"relay": "blower", "state": True, "duration": 5},
        ],
        "all_on_test": [
            {"relay": "uv", "state": True, "duration": 0},
            {"relay": "brush", "state": True, "duration": 0},
            {"relay": "blower", "state": True, "duration": 3},
        ]
    }
    
    if sequence_name not in sequences:
        return jsonify({"error": "Unknown sequence"}), 404
    
    sequence = sequences[sequence_name]
    threading.Thread(target=run_custom_sequence, args=(sequence,), daemon=True).start()
    
    return jsonify({
        "success": True,
        "sequence": sequence_name,
        "steps": len(sequence)
    })


# ========================================
# CLEANUP
# ========================================

def cleanup():
    """Cleanup GPIO on exit."""
    if RPI_AVAILABLE and relay_lines:
        print("\n🧹 Cleaning up GPIO...")
        try:
            all_relays_off()
            for line in relay_lines.values():
                line.release()
            print("✅ GPIO Cleaned")
        except Exception as e:
            print(f"⚠️ GPIO cleanup error: {e}")


if __name__ == "__main__":
    print("\n" + "="*60)
    print("🔧 RELAY TESTING & ADJUSTMENT TOOL")
    print("="*60)
    print(f"GPIO: {'YES ✅' if RPI_AVAILABLE else 'NO ⚠️ (Simulation)'}")
    print(f"Relays configured: {len(GPIO_PINS)}")
    print(f"\n🌐 Testing Interface: http://localhost:5001")
    print("="*60 + "\n")
    
    try:
        app.run(debug=True, host="0.0.0.0", port=5001)
    except KeyboardInterrupt:
        print("\n⚠️ Shutting down...")
    finally:
        cleanup()