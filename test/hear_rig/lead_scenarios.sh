#!/bin/bash
# NOVA-LEAD v2 scenario rig (2026-11-26): the real page + the real voice brain + the engine stand-in, no pod.
# usage: lead_scenarios.sh <outdir> [scenario ...]     (keys from the environment: OPENAI_API_KEY)
# Each scenario prints its transcript (who said what, t), the time from the greeting to the game, and the backups used.
R=$(cd $(dirname $(readlink -f $0))/../.. && pwd); OUT=${1:-/tmp/lead-sc}; shift; mkdir -p $OUT
export HEAR_RIG_DIR=${HEAR_RIG_DIR:-/tmp/nova-hear-rig}
F4_FLAGS='{"shoulder":true,"pipfresh":true,"warmgate":true,"matchcut":true,"heneutral":true,"ambstill":true,"noblink":true,"split":true,"hear":true,"v2vintro":true,"react":true,"live2":true,"barge":true,"lead":true}' bash $R/test/hear_rig/deploy.sh >/dev/null
declare -A EV X G B
[ -f $HEAR_RIG_DIR/kid/cafe.wav ] || python3 $R/test/hear_rig/make_room.py $HEAR_RIG_DIR/kid
EV[normal]="NAME:open:0.6:hi_im_shuki;CHAT:open:0.7:yes_i_love_dancing;LIGHT:hit:3"
EV[silent]="";                                                                                   X[silent]="&shrug=off"
EV[chatty]="NAME:open:0.6:chatty1;CHAT:open:0.7:chatty2;LIGHT:open:1.5:chatty3;LIGHT:hit:6"
EV[questions]="NAME:open:0.6:can_you_hear_me;NAME:open:0.7:hi_im_shuki;CHAT:open:0.7:what_now;LIGHT:open:1.2:what_do_i_do;LIGHT:hit:5"
EV[prenoise]=":open:6.3:hi_im_shuki;NAME:open:0.6:hi_im_shuki;CHAT:open:0.7:yes_i_love_dancing;LIGHT:hit:3"   # 2026-11-27: he talks BEHIND THE CURTAIN - no answer, no sound of hers before the reveal
EV[late]="NAME:open:16:hi_im_shuki;CHAT:open:0.7:yes_i_love_dancing;LIGHT:hit:3"   # 2026-11-29 NO MONOLOGUE: silent through greeting + one re-ask (she then waits, silent), THEN he answers - she carries on
EV[rafi]="NAME:open:0.6:real_my_name_is_rafi;CHAT:open:0.7:yes_i_love_dancing;LIGHT:hit:3"   # 2026-11-29: a real voice in a cafe (clips cut from a play, kept outside the repo)
EV[rafi1]="NAME:open:0.6:real_rafi;CHAT:open:0.7:yes_i_love_dancing;LIGHT:hit:3"
EV[rafi2]="NAME:open:0.6:real_hi_im_rafi;CHAT:open:0.7:yes_i_love_dancing;LIGHT:hit:3"
EV[refusal]="NAME:open:0.6:hi_im_shuki;CHAT:open:0.7:i_dont_want_to"
EV[noise]="NAME:open:0.6:garble1;NAME:open:1.0:hum;CHAT:open:0.7:garble1;LIGHT:hit:4"
EV[game]="NAME:open:0.6:hi_im_shuki;CHAT:open:0.7:yes_i_love_dancing;LIGHT:hit:3"   # 2026-11-29 MUSIC2: the whole game + ending (no until=game); he talks in hold #2, answers "fun?" at the end
X[game]=""; G[game]="gameat=24.6:can_you_hear_me endq=yes_i_love_dancing strip=1 replay=frozen-body,frozen-body,still-sway,dance-hype"
# 2026-11-30 (Refael's play, pod t3btfj2idupvch): his name, then 0.5 s after his last word a short noise (cafe babble). The
#   noise is dropped; her answer to the name must not be lost (pod LIVE2_OWE). Clip hi_im_shuki has 0.7 s of silence at its
#   end, so next:0.3 = 1.0 s after his last word = about 0.5 s after his turn ended (live: 0.62 s). At -0.2 the noise joined
#   his own turn (no VAD stop between); at +0.5 her answer was sometimes already playing and the mic gate shut
#   the noise out - rig 2026-11-30; live it started 0.6 s after his turn ended, before her answer was out.)
EV[namenoise]="NAME:open:0.6:hi_im_shuki;*:next:0.3:noise_short;CHAT:open:0.7:yes_i_love_dancing;LIGHT:hit:3"
# 2026-11-30 LOUD ROOM: the normal child with a cafe under everything from the first second (pod ROOM); must reach the game
EV[cafe]="NAME:open:0.6:hi_im_shuki;CHAT:open:0.7:yes_i_love_dancing;LIGHT:hit:3"; B[cafe]="bg=cafe:0.5"   # babble -36 dBFS, his voice ~18 dB over it [CLI-FILL]
EV[cafeloud]="${EV[cafe]}"; B[cafeloud]="bg=cafe:1"   # babble -30 dBFS (12 dB): 2026-11-30 NOT reached - the VAD never closes on 6 talkers, his name drowns
EV[talkover]="NAME:open:0.6:hi_im_shuki;CHAT:over:0.9:wait_wait;CHAT:open:0.8:yes_i_love_dancing;LIGHT:over:0.8:what_do_i_do;LIGHT:hit:6"
for s in ${@:-normal silent chatty questions refusal noise talkover}; do
  python3 $R/test/hear_rig/run.py $OUT/$s name=$s lang=en NOVA_HEAR=1 NOVA_KID_EVENTS=1 NOVA_INTRO_ANSWER=1 NOVA_V2V_INTRO=1 NOVA_FAST_KID=1 NOVA_UTT_MAP=1 \
    NOVA_TX_CONF=1 NOVA_TX_CONF_MIN=-9 NOVA_RT_EFFORT=${NOVA_RT_EFFORT:-minimal} NOVA_TRACE=1 NOVA_LIVE2=1 NOVA_BARGE=1 NOVA_LEAD=1 echo=0.3 \
    "ev=${EV[$s]}" ${B[$s]} $( [ -n "${G[$s]}" ] && echo "${G[$s]} cap=${GCAP:-300}" || echo "until=game cap=${CAP:-75}" ) "extra=&debug=1${X[$s]}${RIG_EXTRA}" > $OUT/$s.txt 2>&1
  sed -n '/=== TRANSCRIPT/,/TIME TO GAME/p' $OUT/$s.txt
  python3 $R/test/hear_rig/answer_latency.py $OUT/$s/page.json $HEAR_RIG_DIR/kid
  [ -n "${G[$s]}" ] && python3 $R/test/hear_rig/game_check.py $OUT/$s/page.json $OUT/$s/rtlk.log
done
