# Superseded development run

This completed run is retained for auditability but is excluded from method
decisions.  The first D2-OV implementation invoked the empty onboard-delivery
operator even for vehicles with no onboard orders.  This did not change routes,
acceptance decisions, or completed orders, but inflated fallback-attempt counts
and runtime.  The frozen protocol requires an onboard order before invoking the
vehicle-level fallback.  The corrected same-input run is stored separately as
`dynamic_d2ov_debug_v2_corrected`.
