document.addEventListener("DOMContentLoaded", () => {
    // UI Elements
    const tabBtns = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');
    const motorResults = document.getElementById('motorResults');
    const missionResults = document.getElementById('missionResults');

    const motorSelect = document.getElementById('motorSelect');
    const alloySelect = document.getElementById('alloySelect');
    const runMotorBtn = document.getElementById('runMotorBtn');
    const autoSizeCheck = document.getElementById('autoSize');

    const runMissionBtn = document.getElementById('runMissionBtn');

    const loader = document.getElementById('loader');

    // Fetch initial config
    fetch('/api/config')
        .then(res => res.json())
        .then(data => {
            // Populate Motors
            data.motors.forEach(m => {
                const opt = document.createElement('option');
                opt.value = m;
                opt.textContent = m;
                if (m === 'Hadron_09') opt.selected = true;
                motorSelect.appendChild(opt);
            });

            // Populate Alloys
            data.alloys.forEach(a => {
                const opt = document.createElement('option');
                opt.value = a.yield;
                opt.textContent = a.name;
                alloySelect.appendChild(opt);
            });
        });

    // Tab Switching Logic
    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            tabBtns.forEach(b => b.classList.remove('active'));
            tabContents.forEach(c => c.style.display = 'none');

            btn.classList.add('active');
            const target = btn.getAttribute('data-target');
            document.getElementById(target).style.display = 'block';

            if (target === 'motor-tab') {
                motorResults.style.display = 'block';
                missionResults.style.display = 'none';
            } else {
                motorResults.style.display = 'none';
                missionResults.style.display = 'block';
            }
        });
    });

    const optimizeStructures = document.getElementById('optimizeStructures');
    const overrideCaseThickness = document.getElementById('overrideCaseThickness');

    // Disable thickness input if optimizing
    optimizeStructures.addEventListener('change', (e) => {
        if (e.target.checked) {
            overrideCaseThickness.disabled = true;
            overrideCaseThickness.style.opacity = 0.5;
        } else {
            overrideCaseThickness.disabled = false;
            overrideCaseThickness.style.opacity = 1;
        }
    });

    // Run Motor Sim
    runMotorBtn.addEventListener('click', () => {
        loader.style.display = 'flex';
        const payload = {
            motor_name: motorSelect.value,
            auto_size: autoSizeCheck.checked,
            alloy_yield: alloySelect.value,
            target_pressure: document.getElementById('targetPressure').value,
            override_d_case_ext: document.getElementById('overrideCaseOd').value,
            override_case_thickness: overrideCaseThickness.value,
            optimize_structures: optimizeStructures.checked
        };

        fetch('/api/simulate/motor', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        })
            .then(res => res.json())
            .then(data => {
                loader.style.display = 'none';
                if (data.error) {
                    alert("Error: " + data.error);
                    return;
                }

                // Update KPIs
                document.getElementById('valImpulse').textContent = data.kpis.impulse;
                document.getElementById('valClass').textContent = data.kpis.impulse_class;
                document.getElementById('valPressure').textContent = data.kpis.peak_pressure;
                document.getElementById('valThrust').textContent = data.kpis.peak_thrust;
                document.getElementById('valTime').textContent = data.kpis.burn_time;

                // Update Plot
                document.getElementById('plotPlaceholder').style.display = 'none';
                const plotImg = document.getElementById('telemetryPlot');
                plotImg.style.display = 'block';
                plotImg.src = data.plot;

                // Update Structures
                document.getElementById('str_case_vm').textContent = data.structures.case_von_mises + " MPa";
                document.getElementById('str_case_sf').textContent = data.structures.case_sf;
                document.getElementById('str_case_thick').textContent = data.structures.case_thickness_used + " mm";
                document.getElementById('str_telles').textContent = data.structures.telles_thickness + " mm";
                document.getElementById('str_bulk').textContent = data.structures.bulkhead_thickness + " mm";
                document.getElementById('str_fast').textContent = data.structures.fastener_sf;
                document.getElementById('str_fast_d').textContent = data.structures.fastener_diameter;
            })
            .catch(err => {
                loader.style.display = 'none';
                alert("Connection error.");
                console.error(err);
            });
    });

    // Run Mission Optimizer
    runMissionBtn.addEventListener('click', () => {
        loader.style.display = 'flex';
        const payload = {
            alt_target_a_m: document.getElementById('alt_a').value,
            dry_mass_a_kg: document.getElementById('mass_a').value,
            alt_target_b_m: document.getElementById('alt_b').value,
            dry_mass_b_kg: document.getElementById('mass_b').value,
            motor_od_mm: document.getElementById('mot_od').value,
            motor_core_mm: document.getElementById('mot_id').value
        };

        fetch('/api/simulate/mission', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        })
            .then(res => res.json())
            .then(data => {
                loader.style.display = 'none';
                if (data.error) {
                    document.getElementById('missionOutput').textContent = "ERROR: " + data.error;
                } else {
                    document.getElementById('missionOutput').textContent = data.output;
                }
            })
            .catch(err => {
                loader.style.display = 'none';
                document.getElementById('missionOutput').textContent = "Connection error.";
            });
    });
});
