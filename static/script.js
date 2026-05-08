document.addEventListener("DOMContentLoaded", () => {
    // UI Elements
    const tabBtns = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');
    const motorResults = document.getElementById('motorResults');
    const missionResults = document.getElementById('missionResults');
    const grainResults = document.getElementById('grainResults');

    const motorSelect = document.getElementById('motorSelect');
    const alloySelect = document.getElementById('alloySelect');
    const runMotorBtn = document.getElementById('runMotorBtn');
    const autoSizeCheck = document.getElementById('autoSize');

    const runMissionBtn = document.getElementById('runMissionBtn');

    const customQuarkToggle = document.getElementById('customQuarkToggle');
    const customQuarkFields = document.getElementById('customQuarkFields');
    const libraryMotorFields = document.getElementById('libraryMotorFields');
    const nozzlePanel = document.getElementById('nozzlePanel');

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

            // Populate Grain Propellants
            if (data.propellants) {
                const grainPropSelect = document.getElementById('grainPropellant');
                data.propellants.forEach(p => {
                    const opt = document.createElement('option');
                    opt.value = p.id;
                    opt.textContent = p.name;
                    opt.dataset.rho = p.rho_ideal;
                    grainPropSelect.appendChild(opt);
                });
            }
        });

    // Fetch initial grain history
    fetch('/api/grains')
        .then(res => res.json())
        .then(data => {
            if (data.success && data.grains) {
                const tbody = document.querySelector('#grainTable tbody');
                data.grains.forEach(g => addGrainRow(tbody, g));
            }
        });

    function addGrainRow(tbody, g) {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td>${g.ID}</td>
            <td>${g['Propelente']}</td>
            <td>${g['Data']}</td>
            <td>${g['Massa [g]']}</td>
            <td>${g['Densidade [g/cm3]']}</td>
            <td>${g['%']}</td>
            <td style="font-weight:bold; color: ${g['SITUACAO'] === 'USÁVEL' ? '#00E676' : '#ff4444'}">${g['SITUACAO']}</td>
        `;
        tbody.appendChild(tr);
    }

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
                grainResults.style.display = 'none';
            } else if (target === 'mission-tab') {
                motorResults.style.display = 'none';
                missionResults.style.display = 'block';
                grainResults.style.display = 'none';
            } else if (target === 'grain-tab') {
                motorResults.style.display = 'none';
                missionResults.style.display = 'none';
                grainResults.style.display = 'block';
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

    // Toggle Custom Quark Mode
    customQuarkToggle.addEventListener('change', (e) => {
        if (e.target.checked) {
            customQuarkFields.style.display = 'block';
            libraryMotorFields.style.display = 'none';
            document.getElementById('targetPressure').value = document.getElementById('quarkMeop').value;
        } else {
            customQuarkFields.style.display = 'none';
            libraryMotorFields.style.display = 'block';
            nozzlePanel.style.display = 'none';
        }
    });

    // Run Motor Sim
    runMotorBtn.addEventListener('click', () => {
        loader.style.display = 'flex';
        
        let motorName = motorSelect.value;
        let customMotor = null;
        let pTarget = document.getElementById('targetPressure').value;

        if (customQuarkToggle.checked) {
            motorName = document.getElementById('customMotorName').value || 'Custom Motor';
            pTarget = document.getElementById('quarkMeop').value;
            customMotor = {
                name: motorName,
                propellant: document.getElementById('quarkPropellant').value,
                Dc: document.getElementById('quarkDc').value,
                Lc: document.getElementById('quarkLc').value,
                Do: document.getElementById('quarkDo').value,
                do: document.getElementById('quarkdi').value,
                Lo: document.getElementById('quarkLo').value,
                N: document.getElementById('quarkN').value,
                target_meop: pTarget,
                core_inhibited: 1,
                ends_inhibited: 1,
                outer_inhibited: 0
            };
        }

        const payload = {
            motor_name: motorName,
            auto_size: autoSizeCheck.checked,
            alloy_yield: alloySelect.value,
            target_pressure: pTarget,
            override_d_case_ext: document.getElementById('overrideCaseOd').value,
            override_case_thickness: overrideCaseThickness.value,
            optimize_structures: optimizeStructures.checked,
            custom_motor: customMotor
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

                // Update Nozzle if present
                if (data.nozzle && customQuarkToggle.checked) {
                    nozzlePanel.style.display = 'block';
                    document.getElementById('noz_dt').textContent = data.nozzle.dt;
                    document.getElementById('noz_de').textContent = data.nozzle.de;
                    document.getElementById('noz_lc').textContent = data.nozzle.lc;
                    document.getElementById('noz_ld').textContent = data.nozzle.ld;
                    document.getElementById('noz_lo').textContent = data.nozzle.lo;
                } else {
                    nozzlePanel.style.display = 'none';
                }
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

    // Run Grain Evaluation
    const grainPropSelect = document.getElementById('grainPropellant');
    const saveGrainBtn = document.getElementById('saveGrainBtn');
    
    // Real-time calc helper
    function calcGrain() {
        const od = parseFloat(document.getElementById('grainOd').value) || 0;
        const id = parseFloat(document.getElementById('grainId').value) || 0;
        const l = parseFloat(document.getElementById('grainL').value) || 0;
        const m = parseFloat(document.getElementById('grainM').value) || 0;
        
        const a_ext = Math.PI * Math.pow(od/10, 2) / 4;
        const a_int = Math.PI * Math.pow(id/10, 2) / 4;
        const area = a_ext - a_int;
        const vol = area * (l/10);
        
        let rho_ideal = 1.841;
        if (grainPropSelect.options[grainPropSelect.selectedIndex]) {
            rho_ideal = parseFloat(grainPropSelect.options[grainPropSelect.selectedIndex].dataset.rho) || 1.841;
        }

        if (vol > 0 && m > 0) {
            const rho_real = m / vol;
            const pct = rho_real / rho_ideal;
            
            document.getElementById('grainResVol').textContent = vol.toFixed(2);
            document.getElementById('grainResRho').textContent = rho_real.toFixed(3);
            document.getElementById('grainResIdeal').textContent = rho_ideal.toFixed(3);
            document.getElementById('grainResPct').textContent = (pct * 100).toFixed(1) + '%';
            
            const statusEl = document.getElementById('grainResStatus');
            if (pct >= 0.95) {
                statusEl.textContent = "USÁVEL";
                statusEl.style.color = "#00E676";
            } else {
                statusEl.textContent = "NÃO USÁVEL";
                statusEl.style.color = "#ff4444";
            }
            document.getElementById('grainCalcResult').style.display = 'block';
        }
    }

    ['grainPropellant', 'grainOd', 'grainId', 'grainL', 'grainM'].forEach(id => {
        document.getElementById(id).addEventListener('input', calcGrain);
        document.getElementById(id).addEventListener('change', calcGrain);
    });

    saveGrainBtn.addEventListener('click', () => {
        const payload = {
            propellant: document.getElementById('grainPropellant').value,
            d_ext: document.getElementById('grainOd').value,
            d_int: document.getElementById('grainId').value,
            length: document.getElementById('grainL').value,
            mass: document.getElementById('grainM').value
        };

        fetch('/api/grains', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        })
        .then(res => res.json())
        .then(data => {
            if (data.error) {
                alert("Error: " + data.error);
            } else if (data.success && data.grain) {
                const tbody = document.querySelector('#grainTable tbody');
                addGrainRow(tbody, data.grain);
                // Highlight the new row briefly
                const lastRow = tbody.lastElementChild;
                lastRow.style.backgroundColor = 'rgba(0, 230, 118, 0.2)';
                setTimeout(() => lastRow.style.backgroundColor = '', 2000);
            }
        })
        .catch(err => {
            alert("Connection error.");
        });
    });
});
