// Checks app/web/stamina.js, the Link card's stamina wheel drawn as the game's HUD draws it, against what the game's own
// frame showed (the recomp's frame dump at stamina 1,800 with 3,000 the most, 2026-12-18: docs/RESEARCH.md "Link's
// stamina") and the rules of the game's shader (bgsh/CircleGaugeThreshold_00.glsl):
//   - the first wheel full, the second's arc from 12 o'clock counter-clockwise to 0.80 of a turn (the dump: green to
//     0.705 then the sprint's red stretch to 0.81, the end softened over 0.008), the third dark: no cap, no charge rings;
//   - the first wheel's green turns red below frame 11 of Gauge (a stamina under 110), from the animation's own keys;
//   - out of breath: the dark red rings in the green ones' place, pulsing with the part's Loop;
//   - the pixels: the rings put over one another in linear light, written in sRGB.
// The part is the test's own copy of the export of game 1.4.3's PaStaminaGauge_00 (iconparts.py, 2026-12-18; its ring
// 24 pictures, the materials left out), so the check runs without the game's files; where cache/ holds the real export
// (this PC), the checks run on that too.
//
//   node spike/test_stamina.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts, loadScript } = require('./jskit');

const PART = {"layers":[{"name":"P_BaseGaugeWhite_00","tex":"Stamina_00~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":0.0157,"color":[255,255,255,255],"black":[0,0,0,0],"panes":["P_BaseGaugeWhite_00","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_BaseGaugeWhite_01","tex":"Stamina_01~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":0.0157,"color":[255,255,255,255],"black":[0,0,0,0],"panes":["P_BaseGaugeWhite_01","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_BaseGaugeWhite_02","tex":"Stamina_02~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":0.0157,"color":[255,255,255,255],"black":[0,0,0,0],"panes":["P_BaseGaugeWhite_02","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_BaseGauge_00","tex":"Stamina_00~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":0.7843,"color":[0,0,0,255],"black":[0,0,0,0],"panes":["P_BaseGauge_00","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_BaseGauge_01","tex":"Stamina_01~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":0.7843,"color":[0,0,0,255],"black":[0,0,0,0],"panes":["P_BaseGauge_01","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_BaseGauge_02","tex":"Stamina_02~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":0.7843,"color":[0,0,0,255],"black":[0,0,0,0],"panes":["P_BaseGauge_02","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeMain_00","tex":"Stamina_00~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[0,227,26,255],"black":[0,227,26,0],"panes":["P_GaugeMain_00","N_Main_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,true,false,true,true],"user":{"__CUS_Vec2_0":[2.0,0.0],"__CUS_Vec2_1":[0.0,0.66],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeMain_01","tex":"Stamina_01~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[0,227,26,255],"black":[0,227,26,0],"panes":["P_GaugeMain_01","N_Main_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,true,false,true,true],"user":{"__CUS_Vec2_0":[2.0,0.0],"__CUS_Vec2_1":[0.0,0.01],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeMain_02","tex":"Stamina_02~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[0,227,26,255],"black":[0,227,26,0],"panes":["P_GaugeMain_02","N_Main_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,true,false,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,0.01],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeRecover_00","tex":"Stamina_00~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[80,0,0,255],"black":[0,0,0,0],"panes":["P_GaugeRecover_00","N_Recover_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,false,false,true,true],"user":{"__CUS_Vec2_0":[2.0,0.0],"__CUS_Vec2_1":[0.0,0.66],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeRecover_01","tex":"Stamina_01~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[80,0,0,255],"black":[0,0,0,0],"panes":["P_GaugeRecover_01","N_Recover_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,false,false,true,true],"user":{"__CUS_Vec2_0":[2.0,0.0],"__CUS_Vec2_1":[0.0,0.01],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeRecover_02","tex":"Stamina_02~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[80,0,0,255],"black":[0,0,0,0],"panes":["P_GaugeRecover_02","N_Recover_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,false,false,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,0.01],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeSpeed_00","tex":"Stamina_00~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[242,0,0,255],"black":[0,0,0,0],"panes":["P_GaugeSpeed_00","N_Speed_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[false,false,false,true,true],"user":{"__CUS_Vec2_0":[0.0,0.0],"__CUS_Vec2_1":[-2.0,2.0],"__CUS_Vec2_2":[2.0,0.0],"__CUS_Vec2_3":[-2.0,2.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeSpeed_01","tex":"Stamina_01~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[242,0,0,255],"black":[0,0,0,0],"panes":["P_GaugeSpeed_01","N_Speed_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[false,false,false,true,true],"user":{"__CUS_Vec2_0":[0.0,0.0],"__CUS_Vec2_1":[-2.0,2.0],"__CUS_Vec2_2":[2.0,0.0],"__CUS_Vec2_3":[-2.0,2.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeSpeed_02","tex":"Stamina_02~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[242,0,0,255],"black":[0,0,0,0],"panes":["P_GaugeSpeed_02","N_Speed_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[false,false,false,true,true],"user":{"__CUS_Vec2_0":[0.0,0.0],"__CUS_Vec2_1":[-2.0,2.0],"__CUS_Vec2_2":[1.0,0.0],"__CUS_Vec2_3":[-2.0,2.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeGlow_00","tex":"StaminaGlow_00~d","x":0.0,"y":0.0,"w":120.0,"h":120.0,"alpha":0.0,"color":[255,255,255,255],"black":[0,0,0,0],"panes":["P_GaugeGlow_00","N_Glow_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,true,false,true,true],"user":{"__CUS_Vec2_0":[2.0,0.0],"__CUS_Vec2_1":[0.0,0.66],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeGlow_01","tex":"StaminaGlow_01~d","x":0.0,"y":0.0,"w":120.0,"h":120.0,"alpha":0.0,"color":[255,255,255,255],"black":[0,0,0,0],"panes":["P_GaugeGlow_01","N_Glow_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,true,false,true,true],"user":{"__CUS_Vec2_0":[2.0,0.0],"__CUS_Vec2_1":[0.0,0.01],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeGlow_02","tex":"StaminaGlow_02~d","x":0.0,"y":0.0,"w":120.0,"h":120.0,"alpha":0.0,"color":[255,255,255,255],"black":[0,0,0,0],"panes":["P_GaugeGlow_02","N_Glow_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,true,false,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,0.01],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeCharge_00","tex":"Stamina_00~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[0,127,12,255],"black":[0,0,0,0],"panes":["P_GaugeCharge_00","N_Charge_00","N_IsRecovering_00","N_GaugeCharge_00","N_InOut_00","RootPane"],"shown":[true,true,true,true,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.65,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[0.0]}},{"name":"P_GaugeCharge_01","tex":"Stamina_01~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[0,127,12,255],"black":[0,0,0,0],"panes":["P_GaugeCharge_01","N_Charge_00","N_IsRecovering_00","N_GaugeCharge_00","N_InOut_00","RootPane"],"shown":[true,true,true,true,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[0.0]}},{"name":"P_GaugeCharge_02","tex":"Stamina_02~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[0,127,12,255],"black":[0,0,0,0],"panes":["P_GaugeCharge_02","N_Charge_00","N_IsRecovering_00","N_GaugeCharge_00","N_InOut_00","RootPane"],"shown":[true,true,true,true,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[0.0]}},{"name":"P_GaugeChargeGlow_00","tex":"StaminaGlow_00~d","x":0.0,"y":0.0,"w":120.0,"h":120.0,"alpha":0.0,"color":[0,255,34,255],"black":[0,0,0,0],"panes":["P_GaugeChargeGlow_00","C_ChargeGlow_00","N_IsRecovering_00","N_GaugeCharge_00","N_InOut_00","RootPane"],"shown":[true,true,true,true,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.65,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[0.0]}},{"name":"P_GaugeChargeGlow_01","tex":"StaminaGlow_01~d","x":0.0,"y":0.0,"w":120.0,"h":120.0,"alpha":0.0,"color":[0,255,34,255],"black":[0,0,0,0],"panes":["P_GaugeChargeGlow_01","C_ChargeGlow_00","N_IsRecovering_00","N_GaugeCharge_00","N_InOut_00","RootPane"],"shown":[true,true,true,true,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[0.0]}},{"name":"P_GaugeChargeGlow_02","tex":"StaminaGlow_02~d","x":0.0,"y":0.0,"w":120.0,"h":120.0,"alpha":0.0,"color":[0,255,34,255],"black":[0,0,0,0],"panes":["P_GaugeChargeGlow_02","C_ChargeGlow_00","N_IsRecovering_00","N_GaugeCharge_00","N_InOut_00","RootPane"],"shown":[true,true,true,true,true,true],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[0.0]}}],"states":{"IsRecovering":[{"P_GaugeMain_00":{"vis":{"N_Main_00":true}},"P_GaugeMain_01":{"vis":{"N_Main_00":true}},"P_GaugeMain_02":{"vis":{"N_Main_00":true}},"P_GaugeRecover_00":{"vis":{"N_Recover_00":false}},"P_GaugeRecover_01":{"vis":{"N_Recover_00":false}},"P_GaugeRecover_02":{"vis":{"N_Recover_00":false}},"P_GaugeCharge_00":{"vis":{"N_IsRecovering_00":true}},"P_GaugeCharge_01":{"vis":{"N_IsRecovering_00":true}},"P_GaugeCharge_02":{"vis":{"N_IsRecovering_00":true}},"P_GaugeChargeGlow_00":{"vis":{"N_IsRecovering_00":true}},"P_GaugeChargeGlow_01":{"vis":{"N_IsRecovering_00":true}},"P_GaugeChargeGlow_02":{"vis":{"N_IsRecovering_00":true}}},{"P_GaugeMain_00":{"vis":{"N_Main_00":false}},"P_GaugeMain_01":{"vis":{"N_Main_00":false}},"P_GaugeMain_02":{"vis":{"N_Main_00":false}},"P_GaugeRecover_00":{"vis":{"N_Recover_00":true}},"P_GaugeRecover_01":{"vis":{"N_Recover_00":true}},"P_GaugeRecover_02":{"vis":{"N_Recover_00":true}},"P_GaugeCharge_00":{"vis":{"N_IsRecovering_00":false}},"P_GaugeCharge_01":{"vis":{"N_IsRecovering_00":false}},"P_GaugeCharge_02":{"vis":{"N_IsRecovering_00":false}},"P_GaugeChargeGlow_00":{"vis":{"N_IsRecovering_00":false}},"P_GaugeChargeGlow_01":{"vis":{"N_IsRecovering_00":false}},"P_GaugeChargeGlow_02":{"vis":{"N_IsRecovering_00":false}}}]},"loop":{"length":60,"curves":{"P_GaugeRecover_00":{"color0":[[0.0,80.0,0.0],[15.0,150.0,0.0],[29.999,80.0,0.0],[30.0,80.0,0.0],[45.0,150.0,0.0],[60.0,80.0,0.0]],"color1":[[0.0,0.0,0.0],[15.0,40.0,0.0],[29.999,0.0,0.0],[30.0,0.0,0.0],[45.0,40.0,0.0],[60.0,0.0,0.0]],"color2":[[0.0,0.0,0.0]]},"P_GaugeRecover_01":{"color0":[[0.0,80.0,0.0],[15.0,150.0,0.0],[29.999,80.0,0.0],[30.0,80.0,0.0],[45.0,150.0,0.0],[60.0,80.0,0.0]],"color1":[[0.0,0.0,0.0],[15.0,40.0,0.0],[29.999,0.0,0.0],[30.0,0.0,0.0],[45.0,40.0,0.0],[60.0,0.0,0.0]],"color2":[[0.0,0.0,0.0]]},"P_GaugeRecover_02":{"color0":[[0.0,80.0,0.0],[15.0,150.0,0.0],[29.999,80.0,0.0],[30.0,80.0,0.0],[45.0,150.0,0.0],[60.0,80.0,0.0]],"color1":[[0.0,0.0,0.0],[15.0,40.0,0.0],[29.999,0.0,0.0],[30.0,0.0,0.0],[45.0,40.0,0.0],[60.0,0.0,0.0]],"color2":[[0.0,0.0,0.0]]},"P_GaugeSpeed_00":{"color0":[[0.0,255.0,-2.6],[5.0,242.0,0.0],[10.0,255.0,2.6]],"color1":[[0.0,34.0,0.0],[5.0,73.0,0.0],[9.999,34.0,0.0],[10.0,34.0,0.0],[15.0,73.0,0.0],[19.999,34.0,0.0],[20.0,34.0,0.0],[25.0,73.0,0.0],[29.999,34.0,0.0],[30.0,34.0,0.0],[35.0,73.0,0.0],[39.999,34.0,0.0],[40.0,34.0,0.0],[45.0,73.0,0.0],[49.999,34.0,0.0],[50.0,34.0,0.0],[55.0,73.0,0.0],[60.0,34.0,0.0]],"color2":[[0.0,9.0,0.0],[5.0,73.0,0.0],[9.999,9.0,0.0],[10.0,9.0,0.0],[15.0,73.0,0.0],[19.999,9.0,0.0],[20.0,9.0,0.0],[25.0,73.0,0.0],[29.999,9.0,0.0],[30.0,9.0,0.0],[35.0,73.0,0.0],[39.999,9.0,0.0],[40.0,9.0,0.0],[45.0,73.0,0.0],[49.999,9.0,0.0],[50.0,9.0,0.0],[55.0,73.0,0.0],[60.0,9.0,0.0]],"color3":[[0.0,255.0,0.0]]},"P_GaugeSpeed_01":{"color0":[[0.0,255.0,-2.6],[5.0,242.0,0.0],[10.0,255.0,2.6]],"color1":[[0.0,34.0,0.0],[5.0,73.0,0.0],[9.999,34.0,0.0],[10.0,34.0,0.0],[15.0,73.0,0.0],[19.999,34.0,0.0],[20.0,34.0,0.0],[25.0,73.0,0.0],[29.999,34.0,0.0],[30.0,34.0,0.0],[35.0,73.0,0.0],[39.999,34.0,0.0],[40.0,34.0,0.0],[45.0,73.0,0.0],[49.999,34.0,0.0],[50.0,34.0,0.0],[55.0,73.0,0.0],[60.0,34.0,0.0]],"color2":[[0.0,9.0,0.0],[5.0,73.0,0.0],[9.999,9.0,0.0],[10.0,9.0,0.0],[15.0,73.0,0.0],[19.999,9.0,0.0],[20.0,9.0,0.0],[25.0,73.0,0.0],[29.999,9.0,0.0],[30.0,9.0,0.0],[35.0,73.0,0.0],[39.999,9.0,0.0],[40.0,9.0,0.0],[45.0,73.0,0.0],[49.999,9.0,0.0],[50.0,9.0,0.0],[55.0,73.0,0.0],[60.0,9.0,0.0]],"color3":[[0.0,255.0,0.0]]},"P_GaugeSpeed_02":{"color0":[[0.0,255.0,-2.6],[5.0,242.0,0.0],[10.0,255.0,2.6]],"color1":[[0.0,34.0,0.0],[5.0,73.0,0.0],[9.999,34.0,0.0],[10.0,34.0,0.0],[15.0,73.0,0.0],[19.999,34.0,0.0],[20.0,34.0,0.0],[25.0,73.0,0.0],[29.999,34.0,0.0],[30.0,34.0,0.0],[35.0,73.0,0.0],[39.999,34.0,0.0],[40.0,34.0,0.0],[45.0,73.0,0.0],[49.999,34.0,0.0],[50.0,34.0,0.0],[55.0,73.0,0.0],[60.0,34.0,0.0]],"color2":[[0.0,9.0,0.0],[5.0,73.0,0.0],[9.999,9.0,0.0],[10.0,9.0,0.0],[15.0,73.0,0.0],[19.999,9.0,0.0],[20.0,9.0,0.0],[25.0,73.0,0.0],[29.999,9.0,0.0],[30.0,9.0,0.0],[35.0,73.0,0.0],[39.999,9.0,0.0],[40.0,9.0,0.0],[45.0,73.0,0.0],[49.999,9.0,0.0],[50.0,9.0,0.0],[55.0,73.0,0.0],[60.0,9.0,0.0]],"color3":[[0.0,255.0,0.0]]}}},"curves":{"Gauge":{"length":300,"layers":{"P_GaugeMain_00":{"black0":[[1.0,242.0,0.0],[11.0,242.0,0.0],[11.0,0.0,0.0]],"black1":[[1.0,0.0,0.0],[11.0,0.0,0.0],[11.0,227.0,0.0]],"black2":[[1.0,0.0,0.0],[11.0,0.0,0.0],[11.0,26.0,0.0]],"color0":[[0.0,242.0,0.0],[11.0,242.0,0.0],[11.0,0.0,0.0]],"color1":[[0.0,0.0,0.0],[11.0,0.0,0.0],[11.0,227.0,0.0]],"color2":[[0.0,0.0,0.0],[11.0,0.0,0.0],[11.0,26.0,0.0]],"user:__CUS_Vec2_0:0":[[0.0,0.01,0.0],[1.0,0.01,0.0],[1.0,0.01,0.01],[200.0,2.0,0.01]]},"P_GaugeMain_01":{"black0":[[1.0,242.0,0.0],[11.0,242.0,0.0],[11.0,0.0,0.0]],"black1":[[1.0,0.0,0.0],[11.0,0.0,0.0],[11.0,227.0,0.0]],"black2":[[1.0,0.0,0.0],[11.0,0.0,0.0],[11.0,26.0,0.0]],"color0":[[0.0,242.0,0.0],[11.0,242.0,0.0],[11.0,0.0,0.0]],"color1":[[0.0,0.0,0.0],[11.0,0.0,0.0],[11.0,227.0,0.0]],"color2":[[0.0,0.0,0.0],[11.0,0.0,0.0],[11.0,26.0,0.0]],"user:__CUS_Vec2_0:0":[[100.0,0.0,0.01],[300.0,2.0,0.01]]},"P_GaugeMain_02":{"black0":[[1.0,242.0,0.0],[11.0,242.0,0.0],[11.0,0.0,0.0]],"black1":[[1.0,0.0,0.0],[11.0,0.0,0.0],[11.0,227.0,0.0]],"black2":[[1.0,0.0,0.0],[11.0,0.0,0.0],[11.0,26.0,0.0]],"color0":[[0.0,242.0,0.0],[11.0,242.0,0.0],[11.0,0.0,0.0]],"color1":[[0.0,0.0,0.0],[11.0,0.0,0.0],[11.0,227.0,0.0]],"color2":[[0.0,0.0,0.0],[11.0,0.0,0.0],[11.0,26.0,0.0]],"user:__CUS_Vec2_0:0":[[200.0,0.0,0.01],[400.0,2.0,0.01]]},"P_GaugeGlow_02":{"user:__CUS_Vec2_0:0":[[200.0,0.0,0.01],[400.0,2.0,0.01]]},"P_GaugeGlow_01":{"user:__CUS_Vec2_0:0":[[100.0,0.0,0.01],[300.0,2.0,0.01]]},"P_GaugeGlow_00":{"user:__CUS_Vec2_0:0":[[0.0,0.01,0.0],[1.0,0.01,0.0],[1.0,0.01,0.01],[200.0,2.0,0.01]]},"P_GaugeRecover_00":{"user:__CUS_Vec2_0:0":[[0.0,0.01,0.0],[1.0,0.01,0.0],[1.0,0.01,0.01],[200.0,2.0,0.01]]},"P_GaugeRecover_01":{"user:__CUS_Vec2_0:0":[[100.0,0.0,0.01],[300.0,2.0,0.01]]},"P_GaugeRecover_02":{"user:__CUS_Vec2_0:0":[[200.0,0.0,0.01],[400.0,2.0,0.01]]},"P_GaugeSpeed_00":{"user:__CUS_Vec2_2:0":[[0.0,0.01,0.0],[1.0,0.01,0.0],[1.0,0.01,0.01],[200.0,2.0,0.01]]},"P_GaugeSpeed_01":{"user:__CUS_Vec2_2:0":[[0.0,-1.0,0.01],[300.0,2.0,0.01]]},"P_GaugeSpeed_02":{"user:__CUS_Vec2_2:0":[[100.0,-1.0,0.01],[400.0,2.0,0.01]]},"P_GaugeCharge_00":{"user:__CUS_Vec2_0:0":[[0.0,0.0,0.01],[100.0,1.0,0.01]]},"P_GaugeCharge_01":{"user:__CUS_Vec2_0:0":[[100.0,0.0,0.01],[200.0,1.0,0.01]]},"P_GaugeCharge_02":{"user:__CUS_Vec2_0:0":[[200.0,0.0,0.01],[300.0,1.0,0.01]]},"P_GaugeChargeGlow_00":{"user:__CUS_Vec2_0:0":[[0.0,0.0,0.01],[100.0,1.0,0.01]]},"P_GaugeChargeGlow_01":{"user:__CUS_Vec2_0:0":[[100.0,0.0,0.01],[200.0,1.0,0.01]]},"P_GaugeChargeGlow_02":{"user:__CUS_Vec2_0:0":[[200.0,0.0,0.01],[300.0,1.0,0.01]]}},"panes":{"N_Gauge_00":{"vis":[[0.0,0],[0.01,1]]}}},"GaugeMax":{"length":300,"layers":{"P_BaseGauge_00":{"user:__CUS_Vec2_0:0":[[0.0,0.0,0.01],[100.0,1.0,0.01]]},"P_BaseGauge_01":{"user:__CUS_Vec2_0:0":[[100.0,0.0,0.01],[200.0,1.0,0.01]]},"P_BaseGauge_02":{"user:__CUS_Vec2_0:0":[[200.0,0.0,0.01],[300.0,1.0,0.01]]},"P_BaseGaugeWhite_02":{"user:__CUS_Vec2_0:0":[[200.0,0.0,0.01],[300.0,1.0,0.01]]},"P_BaseGaugeWhite_01":{"user:__CUS_Vec2_0:0":[[100.0,0.0,0.01],[200.0,1.0,0.01]]},"P_BaseGaugeWhite_00":{"user:__CUS_Vec2_0:0":[[0.0,0.0,0.01],[100.0,1.0,0.01]]}},"panes":{"N_Base_00":{"vis":[[0.0,0],[1.0,1]]}}},"GaugeCharge":{"length":300,"layers":{"P_GaugeMain_00":{"user:__CUS_Vec2_1:1":[[0.01,0.02,0.0],[1.0,0.02,0.0],[1.0,0.02,0.01],[100.0,1.01,0.01]]},"P_GaugeMain_01":{"user:__CUS_Vec2_1:1":[[100.0,0.01,0.01],[200.0,1.01,0.01]]},"P_GaugeMain_02":{"user:__CUS_Vec2_1:1":[[200.0,0.01,0.01],[300.0,1.01,0.01]]},"P_GaugeGlow_02":{"user:__CUS_Vec2_1:1":[[200.0,0.01,0.01],[300.0,1.01,0.01]]},"P_GaugeGlow_01":{"user:__CUS_Vec2_1:1":[[100.0,0.01,0.01],[200.0,1.01,0.01]]},"P_GaugeGlow_00":{"user:__CUS_Vec2_1:1":[[0.0,0.02,0.0],[1.0,0.02,0.0],[1.0,0.02,0.01],[100.0,1.01,0.01]]},"P_GaugeRecover_00":{"user:__CUS_Vec2_1:1":[[0.0,0.01,0.0],[1.0,0.01,0.0],[1.0,0.01,0.01],[2.0,0.02,0.01],[2.0,0.02,0.0101],[100.0,1.01,0.0101]]},"P_GaugeRecover_01":{"user:__CUS_Vec2_1:1":[[100.0,0.01,0.01],[200.0,1.01,0.01]]},"P_GaugeRecover_02":{"user:__CUS_Vec2_1:1":[[200.0,0.01,0.01],[300.0,1.01,0.01]]},"P_GaugeCharge_00":{"user:__CUS_Vec2_2:0":[[0.0,0.0,0.5],[0.01,0.005,0.5],[0.01,0.005,0.01],[99.0,0.995,0.01],[99.0,0.995,0.005],[100.0,1.0,0.005],[100.0,1.0,0.00995]]},"P_GaugeCharge_01":{"user:__CUS_Vec2_2:0":[[100.0,0.0,0.015],[101.0,0.015,0.015],[101.0,0.015,0.01],[199.0,0.995,0.01],[199.0,0.995,0.005],[200.0,1.0,0.005],[200.0,1.0,0.00995]]},"P_GaugeCharge_02":{"user:__CUS_Vec2_2:0":[[200.0,0.0,0.01],[200.0,0.0,0.015],[201.0,0.015,0.015],[201.0,0.015,0.01],[299.0,0.995,0.01],[299.0,0.995,0.005],[300.0,1.0,0.005]]},"P_GaugeChargeGlow_00":{"user:__CUS_Vec2_2:0":[[0.0,0.0,0.01995],[1.0,0.02,0.01995],[1.0,0.02,0.00995],[100.0,1.005,0.00995],[100.0,1.005,0.01]]},"P_GaugeChargeGlow_01":{"user:__CUS_Vec2_2:0":[[100.0,0.0,0.01003],[100.0,0.0,0.015],[101.0,0.015,0.015],[101.0,0.015,0.01],[200.0,1.005,0.01]]},"P_GaugeChargeGlow_02":{"user:__CUS_Vec2_2:0":[[200.0,0.0,0.01003],[200.0,0.0,0.015],[201.0,0.015,0.015],[201.0,0.015,0.01],[300.0,1.005,0.01]]}},"panes":{"N_GaugeCharge_00":{"vis":[[299.0,1],[300.0,0]]}}}}};

// sRGB encoding (the standard's formula), for the expected pixels and the page's toSRGB.
const enc = (l) => Math.round(255 * (l <= 0.0031308 ? 12.92 * l : 1.055 * l ** (1 / 2.4) - 0.055));
const fs = require('fs');
const path = require('path');
const { curveAt } = loadParts(['images.js'], ['curveAt']);
const S = loadScript('stamina.js', { curveAt, toSRGB: (l) => enc(Math.min(1, Math.max(0, l))), UI_FPS: 30,
                                     Uint8ClampedArray, PARTS: { PaStaminaGauge_00: PART } });

// The test's copy, and the real export where this PC has the game's files built (cache/icon_parts.json).
const parts = [['copy', PART]];
// (the app's data folder: TOTK_NOTES_DATA as totkfmt.DATA takes it, else cache/)
const real = path.join(process.env.TOTK_NOTES_DATA || path.join(__dirname, '..', 'cache'), 'icon_parts.json');
const realPart = fs.existsSync(real) && JSON.parse(fs.readFileSync(real, 'utf8')).PaStaminaGauge_00;
if (realPart) parts.push(['cache', realPart]);
else console.log(`SKIP  the real export (${real} not built here)`);
const shows = (L, f) => L.visible && S.gaugeAt(L.arc, f) > 0.5;
const colour = (L, rgb) => L.color.slice(0, 3).every((c, i) => Math.round(c) === rgb[i]);

for (const [which, part] of parts) {
  const looks = (now, max, tired = false, loop = 0) => {
    const out = {};
    for (const L of S.staminaLooks(part, now, max, tired, loop)) out[L.layer.name] = L;
    return out;
  };
  const t = (name) => `${which}: ${name}`;
  // The dumped frame's state.
  let w = looks(1800, 3000);
  check(t('1,800 of 3,000: the first wheel full (not capped at the layout\'s 0.66)'),
        [0.05, 0.5, 0.7, 0.95].every((f) => shows(w.P_GaugeMain_00, f)), w.P_GaugeMain_00.arc);
  check(t('... the second wheel green from 12 o\'clock counter-clockwise to 0.80 of a turn'),
        [0.02, 0.4, 0.7, 0.79].every((f) => shows(w.P_GaugeMain_01, f)) && ![0.81, 0.9, 0.99].some((f) => shows(w.P_GaugeMain_01, f)),
        w.P_GaugeMain_01.arc);
  check(t('... the third wheel without green'), ![0.1, 0.5, 0.9].some((f) => shows(w.P_GaugeMain_02, f)), w.P_GaugeMain_02.arc);
  check(t('... the dark rings behind all three wheels'), ['P_BaseGauge_00', 'P_BaseGauge_01', 'P_BaseGauge_02']
        .every((n) => [0.05, 0.5, 0.95].every((f) => shows(w[n], f))));
  // Every other picture of the part draws nothing at rest: the charge, out-of-breath and speed rings hidden, the
  // glows transparent (the dumped frame showed none of them).
  const quiet = Object.values(w).filter((L) => !/^P_(GaugeMain|BaseGauge|BaseGaugeWhite)_0\d$/.test(L.layer.name));
  check(t('... nothing else drawn (charge, out of breath, the sprint\'s red, the glows)'),
        quiet.length === 15 && quiet.every((L) => !L.visible || L.alpha <= 0.002),
        quiet.filter((L) => L.visible && L.alpha > 0.002).map((L) => L.layer.name));
  check(t('... green'), colour(w.P_GaugeMain_00, [0, 227, 26]), w.P_GaugeMain_00.color);
  // The most: one wheel and two fifths (1,400: two stamina vessels).
  w = looks(900, 1400);
  check(t('1,400 the most: the first ring dark all round, the second to 0.40, the third none'),
        [0.1, 0.9].every((f) => shows(w.P_BaseGauge_00, f)) && shows(w.P_BaseGauge_01, 0.35) && !shows(w.P_BaseGauge_01, 0.45)
        && !shows(w.P_BaseGauge_02, 0.2), [w.P_BaseGauge_01.arc, w.P_BaseGauge_02.arc]);
  check(t('... 900 of it: the first wheel green to 0.90'), shows(w.P_GaugeMain_00, 0.85) && !shows(w.P_GaugeMain_00, 0.95));
  // Low: the animation's colour keys turn the green red under frame 11.
  w = looks(80, 3000);
  check(t('80: red'), colour(w.P_GaugeMain_00, [242, 0, 0]), w.P_GaugeMain_00.color);
  check(t('... a sliver: to 0.08 of the first wheel'), shows(w.P_GaugeMain_00, 0.06) && !shows(w.P_GaugeMain_00, 0.1));
  check(t('110 and up: green again'), looks(110, 3000).P_GaugeMain_00.color[1] > 200);
  check(t('0: no gauge at all (its group is hidden at frame 0)'), !looks(0, 3000).P_GaugeMain_00.visible);
  // Out of breath: its Loop is 60 frames at 30 a second with a key at its brightest at 15 and 45: a pulse a second.
  w = looks(1500, 3000, true, 15);
  check(t('out of breath: the green rings hidden, the dark red ones shown with the stamina\'s arc'),
        !w.P_GaugeMain_00.visible && shows(w.P_GaugeRecover_00, 0.9) && shows(w.P_GaugeRecover_01, 0.45) && !shows(w.P_GaugeRecover_01, 0.55));
  check(t('... pulsing: frame 15 of the Loop is its brightest key (150, 40, 0)'), colour(w.P_GaugeRecover_00, [150, 40, 0]),
        w.P_GaugeRecover_00.color);
  check(t('... frames 0 and 30 its darkest (80, 0, 0)'), [0, 30].every((f) => colour(looks(1500, 3000, true, f).P_GaugeRecover_00, [80, 0, 0])));
}

// The shader's edges: the end softened over 0.008 of a turn after it, a start of 0 hard.
const arc = S.gaugeArc({ __CUS_Vec2_0: [0.5, 0], __CUS_Vec2_1: [0, 1], __CUS_Vec2_2: [0, 0], __CUS_Vec2_3: [0, 1], __CUS_Float_0: [1] });
check('an arc to 0.5: full at 0.4999, half way at 0.504, gone at 0.508',
      S.gaugeAt(arc, 0.4999) === 1 && Math.abs(S.gaugeAt(arc, 0.504) - 0.5) < 1e-6 && S.gaugeAt(arc, 0.508) === 0,
      [S.gaugeAt(arc, 0.4999), S.gaugeAt(arc, 0.504), S.gaugeAt(arc, 0.508)]);
check('... and full from the first texel after 12 o\'clock', S.gaugeAt(arc, 0.0001) === 1);

// Pixels: the rings' pictures made up as the game's are (82 x 82, rings at their measured radii), Link at 1,800 of 3,000.
const R = [[10.1, 25.9], [28.8, 34.0], [36.7, 40.0]];
const ring = (k) => {
  const a = new Uint8Array(82 * 82);
  for (let y = 0; y < 82; y++) for (let x = 0; x < 82; x++) {
    const r = Math.hypot(x + 0.5 - 41, y + 0.5 - 41);
    a[y * 82 + x] = r >= R[k][0] && r <= R[k][1] ? 255 : 0;
  }
  return { w: 82, h: 82, a };
};
const rings = { 'Stamina_00~d': ring(0), 'Stamina_01~d': ring(1), 'Stamina_02~d': ring(2) };
const px = S.staminaPixels(PART, (n) => rings[n] || null, 1800, 3000, false, 0);
const at = (k, f, p = px, side = 82) => {           // the texel at the middle of ring k, f of a turn from 12 o'clock counter-clockwise
  const sc = side / 82, r = sc * (R[k][0] + R[k][1]) / 2, ang = 2 * Math.PI * f;
  const x = Math.floor(side / 2 - r * Math.sin(ang)), y = Math.floor(side / 2 - r * Math.cos(ang));
  return Array.from(p.data.slice(4 * (y * side + x), 4 * (y * side + x) + 4));
};
const near = (a, b) => a.every((v, i) => Math.abs(v - b[i]) <= 1);
// Green over the dark ring over the faint white one: green, opaque.
const green = [enc(0), enc(227 / 255), enc(26 / 255), 255];
check('pixels: the first wheel green and opaque', px && px.w === 82 && near(at(0, 0.6), green), px && at(0, 0.6));
check('... the second wheel green at 0.40 of a turn', near(at(1, 0.4), green), at(1, 0.4));
// Past the arc: white at 4/255 then black at 200/255 over it, in linear light: colour 1 x 4/255 x 55/255 over the alpha.
const aw = 4 / 255, ab = 200 / 255, a = ab + aw * (1 - ab), c = (aw * (1 - ab)) / a;
const dark = [enc(c), enc(c), enc(c), Math.round(a * 255)];
check('... past it (0.90): the dark ring as the game puts it over the faint white', near(at(1, 0.9), dark), [at(1, 0.9), dark]);
check('... the third wheel dark', near(at(2, 0.3), dark), at(2, 0.3));
check('... nothing between the rings', at(0, 0.5).length === 4 && px.data[4 * (41 * 82 + 41) + 3] === 0);
// Pictures of more texels than the pane's layout pixels (a version with larger textures): the grid is the pictures'.
const ring2 = (k) => {
  const a = new Uint8Array(164 * 164);
  for (let y = 0; y < 164; y++) for (let x = 0; x < 164; x++) {
    const r = Math.hypot(x + 0.5 - 82, y + 0.5 - 82) / 2;
    a[y * 164 + x] = r >= R[k][0] && r <= R[k][1] ? 255 : 0;
  }
  return { w: 164, h: 164, a };
};
const big = { 'Stamina_00~d': ring2(0), 'Stamina_01~d': ring2(1), 'Stamina_02~d': ring2(2) };
const pxb = S.staminaPixels(PART, (n) => big[n] || null, 1800, 3000, false, 0);
check('pictures of 164 x 164 texels: drawn on their own grid, the same wheel', pxb && pxb.w === 164
      && near(at(1, 0.4, pxb, 164), green) && near(at(1, 0.9, pxb, 164), dark), pxb && [pxb.w, at(1, 0.4, pxb, 164)]);
// Putting pictures together, on a made-up part of two full 2 x 2 pictures: grey (128) at half alpha over black, the
// second texel of the grey one half transparent itself. In linear light: 0.5 x 128/255 over black is 0.251 (sRGB 137);
// with the texel's own alpha, 128/255 x 0.5 = 0.251 of 128/255 over black is 0.126 (sRGB 99). Both opaque.
const full = { __CUS_Vec2_0: [1, 0], __CUS_Vec2_1: [0, 1], __CUS_Vec2_2: [0, 0], __CUS_Vec2_3: [0, 1], __CUS_Float_0: [1] };
const mk = (name, color, alpha) => ({ name, tex: name, x: 0, y: 0, w: 2, h: 2, alpha, color, black: [...color.slice(0, 3), 0],
                                      panes: [name], shown: [true], user: full });
const none = { length: 300, layers: {}, panes: {} };
const P2 = { layers: [mk('A', [0, 0, 0, 255], 1), mk('B', [128, 128, 128, 255], 0.5)], states: {},
             loop: { length: 0, curves: {} }, curves: { Gauge: none, GaugeMax: none, GaugeCharge: none } };
const tex2 = { A: { w: 2, h: 2, a: Uint8Array.from([255, 255, 255, 255]) }, B: { w: 2, h: 2, a: Uint8Array.from([255, 128, 255, 255]) } };
const p2 = S.staminaPixels(P2, (n) => tex2[n], 1000, 3000, false, 0);
const t2 = (i) => Array.from(p2.data.slice(4 * i, 4 * i + 4));
const g1 = enc(0.5 * 128 / 255), g2 = enc((128 / 255) * 0.5 * (128 / 255));
check('pictures put together in linear light: grey at half alpha over black', near(t2(0), [g1, g1, g1, 255]), [t2(0), g1]);
check('... and the texel\'s own alpha with the picture\'s', near(t2(1), [g2, g2, g2, 255]), [t2(1), g2]);
check('a picture not loaded yet: nothing drawn (drawn at the next reading)',
      S.staminaPixels(PART, (n) => (n === 'Stamina_01~d' ? null : rings[n]), 1800, 3000, false, 0) === null);

// The card: noteStamina never throws into the live reading that calls it (an export of another shape), and a
// reading without the stamina keeps the wheel shown.
const el = () => ({ className: '', innerHTML: '', title: '', parentNode: null, remove() { this.parentNode = null; },
                    firstChild: { width: 0, height: 0, getContext: () => ({ clearRect() {}, drawImage() {}, putImageData() {} }) },
                    lastChild: { innerHTML: '' } });
const box = { offsetParent: {}, getClientRects: () => [1], firstElementChild: null,
              insertBefore(e) { e.parentNode = this; this.inserted = e; } };
const errors = [];
const C = loadScript('stamina.js', { curveAt, toSRGB: (l) => enc(l), UI_FPS: 30, Uint8ClampedArray, devicePixelRatio: 1,
                                     performance: { now: () => 0 }, ImageData: function ImageData() {},
                                     console: { error: (...a) => errors.push(a) },
                                     document: { createElement: () => el() }, icon: () => null,
                                     PARTS: { PaStaminaGauge_00: { layers: [{ name: 'X', panes: ['X'], shown: [true], color: [0, 0, 0, 0], black: [0, 0, 0, 0],
                                                                            user: { __CUS_Vec2_0: [1, 0] } }],
                                                                  states: {}, loop: { length: 0, curves: {} }, curves: { GaugeCharge: { length: 300, layers: {}, panes: {} } } } } });
let threw = null;
try { C.noteStamina(box, { now: 1500, tired: false, extra: 0 }, 3000); } catch (e) { threw = e; }
check('an export of another shape: noteStamina does not throw, says so once in the console', threw === null && errors.length === 1,
      [String(threw), errors.length]);
const D = loadScript('stamina.js', { curveAt, toSRGB: (l) => enc(l), UI_FPS: 30, Uint8ClampedArray, devicePixelRatio: 1,
                                     performance: { now: () => 0 }, ImageData: function ImageData() {}, console,
                                     document: { createElement: () => el() }, icon: () => null, PARTS: { PaStaminaGauge_00: PART } });
const box2 = { ...box };
D.noteStamina(box2, { now: 1500, tired: false, extra: 0 }, 3000);
const shown = box2.inserted;
D.noteStamina(box2, null, 3000);
check('a reading without the stamina: the wheel stays', shown && shown.parentNode === box2, shown && shown.parentNode);
D.noteStamina(box2, null, null);
check('... the game\'s values gone (no most): the wheel goes', shown.parentNode === null);
done();
