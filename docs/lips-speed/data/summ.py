import json,sys
for p in sys.argv[1:]:
    o=json.load(open(p)); L=o.get('lips') or {}
    print(o['label'], {k:o.get(k) for k in ('face_found_pct','face_px_p50','face_sharp_lapvar','mouth_sharp256','duplicate_pct','longest_frozen_s')}, {k:L.get(k) for k in ('corr_best_lag8','corr_lag8_frames','corr_lag75_ms','lip_motion_speaking','lip_motion_silent','open_in_silence_frames','pucker_frames')}, (o.get('verdict') or {}).get('ALL_NOVA_BARS'))
