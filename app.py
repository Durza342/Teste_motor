import os
import io
import base64
import contextlib
import csv
from datetime import datetime
from flask import Flask, request, jsonify, render_template

import propellants as prop_db

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

# BurnRate imports
from motor_library import MOTOR_LIBRARY, load_motor, MotorConfig
from thrust import calculate_thrust
from structures import StructuralAnalysis, Materials
from analysis import find_optimal_throat, get_grain_mass
from reporting import get_impulse_class
from EzImpulse import design_dual_mission_system

app = Flask(__name__)

# Route to serve the main HTML page
@app.route('/')
def index():
    return render_template('index.html')

# API to get available motors and alloys
@app.route('/api/config')
def get_config():
    motors = list(MOTOR_LIBRARY.keys())
    alloys = [
        {"id": "AL_6061_T6", "name": "Aluminum 6061-T6 (240 MPa)", "yield": Materials.AL_6061_T6},
        {"id": "AL_6063_T5", "name": "Aluminum 6063-T5 (145 MPa)", "yield": Materials.AL_6063_T5},
        {"id": "STEEL_1020_MIN", "name": "Steel 1020 Min (205 MPa)", "yield": Materials.STEEL_1020_MIN},
        {"id": "STEEL_1020_MAX", "name": "Steel 1020 Max (350 MPa)", "yield": Materials.STEEL_1020_MAX}
    ]
    propellants = []
    for p_name in prop_db.PROPELLANT_ID_MAP.keys():
        propellants.append({
            "id": p_name,
            "name": p_name.upper(),
            "rho_ideal": prop_db.get_density(p_name)
        })
    return jsonify({"motors": motors, "alloys": alloys, "propellants": propellants})

# API to run Motor Simulation
@app.route('/api/simulate/motor', methods=['POST'])
def simulate_motor():
    data = request.json
    motor_name = data.get('motor_name', 'Hadron_09')
    auto_size = data.get('auto_size', True)
    alloy_yield = float(data.get('alloy_yield', Materials.AL_6061_T6))
    target_pressure = data.get('target_pressure', None)
    if target_pressure is not None and target_pressure != "":
        target_pressure = float(target_pressure)
    else:
        target_pressure = None

    override_d_case_ext = data.get('override_d_case_ext', None)
    if override_d_case_ext is not None and override_d_case_ext != "":
        override_d_case_ext = float(override_d_case_ext)
    else:
        override_d_case_ext = None
        
    override_case_thickness = data.get('override_case_thickness', None)
    if override_case_thickness is not None and override_case_thickness != "":
        override_case_thickness = float(override_case_thickness)
    else:
        override_case_thickness = None
        
    optimize_structures = data.get('optimize_structures', False)
    
    custom_motor_data = data.get('custom_motor', None)
    
    try:
        if custom_motor_data:
            import math
            custom_name = custom_motor_data.get('name', 'Custom Motor')
            if not custom_name.strip():
                custom_name = 'Custom Motor'
            motor = MotorConfig(
                name=custom_name,
                Dt=10.0, # Will be set by find_optimal_throat
                Ng=int(custom_motor_data.get('N', 3)),
                L=float(custom_motor_data.get('Lo', 57.0)),
                De=float(custom_motor_data.get('Do', 50.95)),
                Di=float(custom_motor_data.get('do', 31.75)),
                prop=custom_motor_data.get('propellant', 'knsb').lower().replace(' ', '_'),
                P_target=float(custom_motor_data.get('target_meop', 4.0)),
                core_surface_inhibited=int(custom_motor_data.get('core_inhibited', 1)),
                ends_surface_inhibited=int(custom_motor_data.get('ends_inhibited', 1)),
                outer_surface_inhibited=int(custom_motor_data.get('outer_inhibited', 0))
            )
            target_pressure = motor.P_target
            auto_size = True
            dc_chamber = float(custom_motor_data.get('Dc', 59.5))
        else:
            motor = load_motor(motor_name)
    except Exception as e:
        return jsonify({"error": str(e)}), 400
        
    if target_pressure is not None:
        motor.P_target = target_pressure

    if auto_size:
        # Find optimal throat to reach target pressure
        with contextlib.redirect_stdout(io.StringIO()):
            optimal_dt = find_optimal_throat(motor, motor.P_target)
            motor.Dt = optimal_dt

    try:
        F, Pc, t, Cf, It = calculate_thrust(10000, motor, 0.95, 6.278)
    except Exception as e:
        return jsonify({"error": f"Simulation failed: {str(e)}"}), 500

    peak_p = np.max(Pc)
    max_f = np.max(F)
    cls = get_impulse_class(It)
    burn_time = t[-1]
    
    # Structural Analysis
    struct_res = StructuralAnalysis.run_full_analysis(
        motor, 
        peak_p, 
        case_yield_strength=alloy_yield,
        override_d_case_ext=override_d_case_ext,
        override_case_thickness=override_case_thickness,
        optimize_structures=optimize_structures
    )

    # Calculate Nozzle Design outputs (mostly relevant for Quark Custom)
    import math
    Ae_At = 6.5  # Standard expansion ratio from Quark spreadsheet
    dt = motor.Dt
    de = math.sqrt(Ae_At) * dt
    beta_rad = math.radians(35.0)
    alpha_rad = math.radians(12.0)
    if custom_motor_data:
        dc = dc_chamber
    else:
        dc = motor.De + 5.0 # Estimate chamber ID based on grain OD for library motors

    # Safeguard for geometry
    if dc <= dt:
        lc_noz = 0
    else:
        lc_noz = (dc - dt) / 2.0 / math.tan(beta_rad)
        
    ld_noz = (de - dt) / 2.0 / math.tan(alpha_rad)
    lo_noz = lc_noz + ld_noz

    # Generate Plot as Base64
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 3.5))
    
    ax1.plot(t, F, color='#00E676', linewidth=1.5)
    ax1.fill_between(t, F, alpha=0.1, color='#00E676')
    ax1.set_xlabel('Time (s)', color='#FFFFFF')
    ax1.set_ylabel('Thrust (N)', color='#FFFFFF')
    ax1.set_title("Thrust Curve", fontsize=9, fontweight='bold', color='#00E676')
    ax1.grid(True, color='#00E676', alpha=0.1)
    ax1.tick_params(colors='white')
    ax1.set_facecolor('#0B0D17')

    ax2.plot(t, Pc, color='#00a0aa', linewidth=1.5)
    ax2.fill_between(t, Pc, alpha=0.1, color='#00a0aa')
    ax2.set_xlabel('Time (s)', color='#FFFFFF')
    ax2.set_ylabel('Pressure (MPa)', color='#FFFFFF')
    ax2.set_title("Chamber Pressure", fontsize=9, fontweight='bold', color='#00a0aa')
    ax2.grid(True, color='#00a0aa', alpha=0.1)
    ax2.tick_params(colors='white')
    ax2.set_facecolor('#0B0D17')

    fig.patch.set_facecolor('#0B0D17')
    plt.tight_layout()

    buf = io.BytesIO()
    plt.savefig(buf, format='png', facecolor='#0B0D17', edgecolor='none')
    buf.seek(0)
    plot_b64 = base64.b64encode(buf.read()).decode('utf-8')
    plt.close(fig)

    return jsonify({
        "success": True,
        "kpis": {
            "impulse": f"{It:.1f}",
            "impulse_class": cls,
            "peak_pressure": f"{peak_p:.2f}",
            "peak_thrust": f"{max_f:.0f}",
            "burn_time": f"{burn_time:.2f}"
        },
        "structures": {
            "case_von_mises": f"{struct_res['case']['von_mises_mpa']:.1f}",
            "case_sf": f"{struct_res['case']['safety_factor']:.2f}",
            "case_thickness_used": f"{struct_res['case']['thickness_mm']:.2f}",
            "telles_thickness": f"{struct_res['telles_vessel']['required_thickness_mm']:.2f}",
            "bulkhead_thickness": f"{struct_res['bulkhead']['required_thickness_mm']:.2f}",
            "fastener_shear": f"{struct_res['fasteners']['shear_stress_mpa']:.1f}",
            "fastener_sf": f"{struct_res['fasteners']['safety_factor']:.2f}",
            "fastener_diameter": f"M{int(struct_res['fasteners']['d_fastener_mm'])}"
        },
        "nozzle": {
            "dt": f"{dt:.2f}",
            "de": f"{de:.2f}",
            "lc": f"{lc_noz:.1f}",
            "ld": f"{ld_noz:.1f}",
            "lo": f"{lo_noz:.1f}"
        },
        "plot": f"data:image/png;base64,{plot_b64}"
    })

# API to run Mission Optimizer
@app.route('/api/simulate/mission', methods=['POST'])
def simulate_mission():
    data = request.json
    try:
        # Capture stdout to return as log
        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            design_dual_mission_system(
                alt_target_a_m=float(data.get('alt_target_a_m', 600)),
                dry_mass_a_kg=float(data.get('dry_mass_a_kg', 3.073)),
                alt_target_b_m=float(data.get('alt_target_b_m', 1200)),
                dry_mass_b_kg=float(data.get('dry_mass_b_kg', 3.500)),
                cd=float(data.get('cd', 0.5)),
                airframe_dia_mm=float(data.get('airframe_dia_mm', 63.5)), # 2.5 * 25.4
                motor_od_mm=float(data.get('motor_od_mm', 56)),
                motor_core_mm=float(data.get('motor_core_mm', 25)),
                propellant=data.get('propellant', 'knsb')
            )
        output = f.getvalue()
        return jsonify({"success": True, "output": output})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# API for Grain Control
GRAIN_CSV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'csv_files', 'grain_control.csv')

def init_grain_csv():
    os.makedirs(os.path.dirname(GRAIN_CSV_PATH), exist_ok=True)
    if not os.path.exists(GRAIN_CSV_PATH):
        with open(GRAIN_CSV_PATH, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['ID', 'Propelente', 'Data', 'Massa [g]', 'Densidade [g/cm3]', '%', 'SITUACAO'])

@app.route('/api/grains', methods=['GET'])
def get_grains():
    init_grain_csv()
    grains = []
    try:
        with open(GRAIN_CSV_PATH, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                grains.append(row)
        return jsonify({"success": True, "grains": grains})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/grains', methods=['POST'])
def add_grain():
    init_grain_csv()
    data = request.json
    try:
        prop = data.get('propellant', 'knsb')
        d_ext = float(data.get('d_ext', 0))
        d_int = float(data.get('d_int', 0))
        length = float(data.get('length', 0))
        mass = float(data.get('mass', 0))
        
        # Calculate volume
        a_ext = np.pi * (d_ext / 10)**2 / 4
        a_int = np.pi * (d_int / 10)**2 / 4
        area = a_ext - a_int
        vol = area * (length / 10)
        
        if vol <= 0:
            return jsonify({"error": "Invalid dimensions."}), 400
            
        rho_real = mass / vol
        rho_ideal = prop_db.get_density(prop)
        pct = rho_real / rho_ideal
        status = "USÁVEL" if pct >= 0.95 else "NÃO USÁVEL"
        
        # Determine ID
        with open(GRAIN_CSV_PATH, 'r', encoding='utf-8') as f:
            row_count = sum(1 for row in f)
        grain_id = row_count  # Since header is row 1
        
        date_str = datetime.now().strftime("%Y-%m-%d")
        
        row_data = [grain_id, prop.upper(), date_str, f"{mass:.1f}", f"{rho_real:.3f}", f"{pct*100:.1f}%", status]
        
        with open(GRAIN_CSV_PATH, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(row_data)
            
        return jsonify({"success": True, "grain": {
            "ID": grain_id,
            "Propelente": prop.upper(),
            "Data": date_str,
            "Massa [g]": f"{mass:.1f}",
            "Densidade [g/cm3]": f"{rho_real:.3f}",
            "%": f"{pct*100:.1f}%",
            "SITUACAO": status
        }})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
