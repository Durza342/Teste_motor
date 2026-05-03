import numpy as np
from scipy.optimize import brentq

class Materials:
    # Yield strengths in MPa
    AL_6061_T6 = 240.0
    AL_6063_T5 = 145.0
    STEEL_1020_MIN = 205.0
    STEEL_1020_MAX = 350.0
    SCREW_TYPICAL_TENSION = 207.0
    SCREW_TYPICAL_SHEAR = SCREW_TYPICAL_TENSION * 0.577

class StructuralAnalysis:
    
    @staticmethod
    def cylinder_stresses(p_max_mpa, d_int_mm, d_ext_mm, yield_strength_mpa):
        """
        Calculates the stresses on a thick-walled cylinder (e.g. motor case).
        Returns stresses in MPa.
        """
        r_int = d_int_mm / 2.0
        r_ext = d_ext_mm / 2.0
        
        # Max stresses occur at the inner wall (r = r_int)
        # Tangential (Hoop) stress
        sigma_t = p_max_mpa * (r_int**2 + r_ext**2) / (r_ext**2 - r_int**2)
        # Radial stress
        sigma_r = -p_max_mpa
        # Longitudinal stress (assuming closed ends)
        sigma_z = p_max_mpa * (r_int**2) / (r_ext**2 - r_int**2)
        
        # Von Mises equivalent stress
        # Using the principal stress form: sqrt( ((s1-s2)^2 + (s2-s3)^2 + (s3-s1)^2) / 2 )
        sigma_v = np.sqrt(((sigma_t - sigma_r)**2 + (sigma_r - sigma_z)**2 + (sigma_z - sigma_t)**2) / 2.0)
        
        # Safety Factor
        safety_factor = yield_strength_mpa / sigma_v if sigma_v > 0 else float('inf')
        
        return {
            "tangential_mpa": sigma_t,
            "radial_mpa": sigma_r,
            "longitudinal_mpa": sigma_z,
            "von_mises_mpa": sigma_v,
            "safety_factor": safety_factor,
            "yield_strength_mpa": yield_strength_mpa
        }

    @staticmethod
    def telles_cylinder_thickness(p_max_mpa, d_int_mm, allowable_stress_mpa, joint_efficiency=1.0, corrosion_allowance_mm=0.0):
        """
        Calculates the minimum required thickness for a cylindrical pressure vessel
        according to Pedro Carlos da Silva Telles / ASME Section VIII Div 1.
        
        Args:
            p_max_mpa: Internal design pressure (MPa)
            d_int_mm: Internal diameter (mm)
            allowable_stress_mpa: Maximum allowable stress of the material (MPa)
            joint_efficiency: Weld joint efficiency factor (E), typically 0.85 to 1.0
            corrosion_allowance_mm: Additional thickness for corrosion (mm)
            
        Returns:
            Dictionary with calculated minimum required thickness and other parameters.
        """
        r_int = d_int_mm / 2.0
        
        # ASME Sec VIII Div 1 / Telles formula for circumferential stress (longitudinal joints)
        # t = (P * R) / (S * E - 0.6 * P)
        denominator = (allowable_stress_mpa * joint_efficiency) - (0.6 * p_max_mpa)
        
        if denominator <= 0:
            # Pressure is too high for this material/formula, or invalid inputs
            t_req = float('inf')
        else:
            t_req = (p_max_mpa * r_int) / denominator
            
        t_total = t_req + corrosion_allowance_mm
        
        return {
            "required_thickness_mm": t_total,
            "structural_thickness_mm": t_req,
            "corrosion_allowance_mm": corrosion_allowance_mm,
            "joint_efficiency": joint_efficiency,
            "allowable_stress_mpa": allowable_stress_mpa
        }

    @staticmethod
    def fastener_analysis(p_max_mpa, d_int_mm, d_fastener_mm, n_fasteners, yield_strength_shear_mpa):
        """
        Calculates safety factors and forces for fasteners (screws/bolts) on the bulkhead.
        """
        # Convert pressure to N/mm^2 (which is exactly MPa)
        area_internal_mm2 = np.pi * (d_int_mm / 2.0)**2
        force_total_n = p_max_mpa * area_internal_mm2
        
        # Force per fastener
        force_per_fastener_n = force_total_n / n_fasteners if n_fasteners > 0 else 0
        
        # Fastener shear area in mm^2
        area_fastener_mm2 = np.pi * (d_fastener_mm / 2.0)**2
        
        # Shear stress on each fastener (MPa)
        tau_fastener_mpa = force_per_fastener_n / area_fastener_mm2 if area_fastener_mm2 > 0 else 0
        
        # Safety Factor for fastener in shear
        sf_fasteners = yield_strength_shear_mpa / tau_fastener_mpa if tau_fastener_mpa > 0 else float('inf')
        
        # Minimum distance to edge (tear-out constraint)
        min_edge_distance_mm = 1.5 * d_fastener_mm
        
        return {
            "force_total_n": force_total_n,
            "force_per_fastener_n": force_per_fastener_n,
            "shear_stress_mpa": tau_fastener_mpa,
            "safety_factor": sf_fasteners,
            "yield_strength_shear_mpa": yield_strength_shear_mpa,
            "min_edge_distance_mm": min_edge_distance_mm
        }

    @staticmethod
    def bulkhead_thickness(p_max_mpa, d_int_mm, yield_strength_mpa, safety_factor_target=2.0):
        """
        Estimates the required thickness of the bulkhead (flat plate).
        Assuming a simply supported edge, standard formula:
        t = r * sqrt( (3 * P * SF * (3 + v)) / (8 * sigma_y) )
        """
        r_int_mm = d_int_mm / 2.0
        v = 0.33  # Poisson ratio for Aluminum
        
        # Required thickness
        t_req_mm = r_int_mm * np.sqrt((3 * p_max_mpa * safety_factor_target * (3 + v)) / (8 * yield_strength_mpa))
        
        return {
            "required_thickness_mm": t_req_mm,
            "safety_factor_target": safety_factor_target,
            "yield_strength_mpa": yield_strength_mpa
        }

    @staticmethod
    def optimize_case_thickness(p_max_mpa, d_int_mm, yield_strength_mpa, target_sf=2.01):
        """Finds the minimum case thickness that satisfies the target safety factor."""
        def sf_error(thickness):
            d_ext_mm = d_int_mm + 2 * thickness
            res = StructuralAnalysis.cylinder_stresses(p_max_mpa, d_int_mm, d_ext_mm, yield_strength_mpa)
            return res['safety_factor'] - target_sf
            
        try:
            # Search between 0.1mm and 50mm thickness
            opt_t = brentq(sf_error, 0.1, 50.0)
            return opt_t
        except ValueError:
            return 1.5875 # Fallback
            
    @staticmethod
    def optimize_fastener_diameter(p_max_mpa, d_int_mm, n_fasteners, yield_strength_shear_mpa, target_sf=2.01):
        """Finds the minimum standard screw size that satisfies the target safety factor."""
        area_internal_mm2 = np.pi * (d_int_mm / 2.0)**2
        force_total_n = p_max_mpa * area_internal_mm2
        force_per_fastener_n = force_total_n / n_fasteners
        
        # tau_req = tau_yield / SF
        tau_req = yield_strength_shear_mpa / target_sf
        
        # A_req = F / tau_req
        a_req = force_per_fastener_n / tau_req
        
        # A = pi * (d/2)^2 => d = sqrt(A * 4 / pi)
        d_req = np.sqrt(a_req * 4 / np.pi)
        
        # Snap to standard metric sizes
        standard_sizes = [3, 4, 5, 6, 8, 10, 12, 14, 16, 20]
        for size in standard_sizes:
            if size >= d_req:
                return size
        return standard_sizes[-1] # Fallback to max

    @staticmethod
    def run_full_analysis(motor, p_max_mpa, case_yield_strength=None, override_d_case_ext=None, override_case_thickness=None, optimize_structures=False):
        """
        Helper method to run all structural analyses for a given motor configuration.
        Provides reasonable defaults if not specified.
        """
        # Assumptions for defaults
        case_yield = case_yield_strength if case_yield_strength is not None else Materials.AL_6061_T6
        bulkhead_yield = Materials.AL_6063_T5
        screw_shear_yield = Materials.SCREW_TYPICAL_SHEAR
        
        # Default fastener settings
        n_fasteners = 6
        
        # Determine geometry
        d_case_ext = override_d_case_ext if override_d_case_ext is not None and override_d_case_ext > 0 else (motor.De + 2 * 1.5875)
        
        if optimize_structures:
            # We want to optimize case thickness given a fixed OD.
            # So d_int = d_ext - 2*thickness
            def sf_error(thickness):
                d_int = d_case_ext - 2 * thickness
                if d_int <= 0: return -100
                res = StructuralAnalysis.cylinder_stresses(p_max_mpa, d_int, d_case_ext, case_yield)
                return res['safety_factor'] - 2.01
                
            try:
                case_thickness = brentq(sf_error, 0.1, d_case_ext/2.1)
            except ValueError:
                case_thickness = 1.5875 # Fallback
            
            d_case_int = d_case_ext - 2 * case_thickness
            d_fastener_mm = StructuralAnalysis.optimize_fastener_diameter(p_max_mpa, d_case_int, n_fasteners, screw_shear_yield, target_sf=2.01)
        else:
            case_thickness = override_case_thickness if override_case_thickness is not None and override_case_thickness > 0 else 1.5875
            d_case_int = d_case_ext - 2 * case_thickness
            d_fastener_mm = 6.0  # M6 screws default
        
        case_results = StructuralAnalysis.cylinder_stresses(
            p_max_mpa=p_max_mpa,
            d_int_mm=d_case_int,
            d_ext_mm=d_case_ext,
            yield_strength_mpa=case_yield
        )
        case_results["thickness_mm"] = case_thickness
        
        fastener_results = StructuralAnalysis.fastener_analysis(
            p_max_mpa=p_max_mpa,
            d_int_mm=d_case_int,
            d_fastener_mm=d_fastener_mm,
            n_fasteners=n_fasteners,
            yield_strength_shear_mpa=screw_shear_yield
        )
        fastener_results["d_fastener_mm"] = d_fastener_mm
        
        bulkhead_results = StructuralAnalysis.bulkhead_thickness(
            p_max_mpa=p_max_mpa,
            d_int_mm=d_case_int,
            yield_strength_mpa=bulkhead_yield,
            safety_factor_target=2.0
        )
        
        telles_results = StructuralAnalysis.telles_cylinder_thickness(
            p_max_mpa=p_max_mpa,
            d_int_mm=d_case_int,
            allowable_stress_mpa=case_yield / 2.0, # Generally S is ultimate/3.5 or yield/1.5, we use yield/2.0 as a conservative placeholder
            joint_efficiency=1.0,
            corrosion_allowance_mm=0.0
        )
        
        return {
            "case": case_results,
            "fasteners": fastener_results,
            "bulkhead": bulkhead_results,
            "telles_vessel": telles_results,
            "d_case_int_mm": d_case_int,
            "d_case_ext_mm": d_case_ext
        }

