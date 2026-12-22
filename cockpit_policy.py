"""Controls DSR must leave entirely to DCS, even when restoring older profiles.

IDs are scoped to a DCS unit. Never infer locks from words such as "fire"
in warning volume labels, or from circuit names on the breaker panel.
"""
_A10 = frozenset("""
    canopy_jettison canopy_jettison_lever_unlock_button
    internal_canopy_actuator_disengage_lever seat_arm_handle
    auxiliary_landing_gear_handle auxiliary_landing_gear_handle_lock_button
    landing_gear_lever emergency_brake
    apu_fire_thandle left_engine_fire_thandle right_engine_fire_thandle
    fire_extinguishing_agent_discharge
    left_engine_fuel_flow_control right_engine_fuel_flow_control
    aileron_emergency_disengage elevator_emergency_disengage
    flaps_emergency_retract speed_brake_emergency_retract
    pitchroll_trim_normemergency_override
    arm_ground_safety_override_cover arm_ground_safety_override_switch
    jettison_countermeasures zeroise_cover zeroise_switch
    apu_onoff engine_operate_left engine_operate_right
""".split())
_SPITFIRE = frozenset("""
    undercarriage throttle propeller_pitch wheel_brakes mixture_lever
""".split())
_TOMCAT = frozenset(["hyd_emerg_flt_cover"])
LOCKED = {
    "A-10C": _A10,
    "A-10C_2": _A10,
    "SpitfireLFMkIX": _SPITFIRE,
    "SpitfireLFMkIXCW": _SPITFIRE,
    "F-14B": _TOMCAT,
    "F-14A-135-GR": _TOMCAT,
    "F-14A-95-GR": _TOMCAT,
    "F-14A-135-GR-Early": _TOMCAT,
    "F-14BU": _TOMCAT,
    "MiG-21Bis": frozenset("""
        can_emr_rel hrns_sep ejection_seat_emergency_oxygen emr_o2
        em_gear_rel em_nose_gear_rel gear_lvr gear_lock em_brk nw_brk
        eng_air_start eng_stop emr_afb_pwr noz_pos
        fire_ext_cvr fire_ext_pwr chute_drop_cvr
        em_msl_jet_cvr msl_lnch inb_pyl_jet_cvr obd_pyl_jet_cvr
        nuk_air_brst nuk_brk_cht nuk_emr_jet nuk_emr_jet_arm nuk_tac_jet nuk_wpn_sel
        sprd_start_cover sprd_drop_cover sprd_pwr sprd_drop_pwr
        srzo_dest_cvr srzo_em_tx srzo_em_tx_cvr
        wpn_rel_cvr wing_drp_tks_cvr bmb_fuz bmb_fuz_cvr
    """.split()),
    "F-5E-3": frozenset("""
        select_jettison_switch flare_jettison_cover
        left_fuel_shutoff_cover right_fuel_shutoff_cover
    """.split()),
    "UH-1H": frozenset("jettison_cover cargo_safety governor_switch".split()),
    "F-4E-45MC": frozenset("""
        emergency_release_cockpit_pressure emergency_wheel_brake wing_fuel_dump
    """.split()),
    "F-16C_50": frozenset("gnd_jett_enable_switch hook_switch zeroize_switch_cover".split()),
    "FA-18C_hornet": frozenset("aux_release_switch spin_recovery_switch spin_rec_cover".split()),
}


def is_locked(aircraft, ctrl):
    return ctrl["id"] in LOCKED.get(aircraft, ())


def enforce_locks(profile):
    for ctrl in profile["controls"]:
        if is_locked(profile["aircraft"], ctrl):
            ctrl["enabled"] = False
            ctrl.pop("fixed_percent", None)
    return profile
