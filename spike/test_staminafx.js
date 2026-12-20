// Checks app/web/stamina.js's other effects of the HUD's stamina wheel (1.4.0), against the rules found in the game's
// code and the keys of its own animations (docs/RESEARCH.md "Link's stamina", 2026-12-19):
//   - the red stretch's frame: 30 x the Gauge frame's fall in a frame x the frame-length scale, kept between 1.4 and 10
//     (0x212994c in 1.4.3): fall x scale / 10 from a fall per second; a sprint's 300 a second at scale 0.25 is 7.5, as
//     measured on the HUD (7.5 and 7.0);
//   - GaugeSpeed g takes 0.01 g of a turn off the green arc's end and shows the red from 0.01 (f - g) - 0.004 to 0.01 f
//     (its keys: Vec2_0.y = 0.01 g, Vec2_0.x and Vec2_2.y = 0.004 + 0.01 g), pulsing with the Loop: (255, 34, 9) at its
//     frame 0, (242, 73, 73) at 5;
//   - the flash: GaugeFull takes N_Glow_00 from 1 to 0 over its 10 frames, the glow pictures (120 layout pixels) showing
//     the rings' arcs; the card plays it when the stamina reaches the most from below, not when the most changed too;
//   - the extra stamina's wheels: Gauge at the extra / 10, at most 200 (two wheels); one wheel of 200 at the place the
//     HUD's layout gives (60 left of the main wheel's centre), from 12 o'clock to 0.2 of a turn; with a second, in
//     Pattern 1, the first full and 38 further left, the second at the place; yellow (240, 240, 12), its dark ring a
//     picture without the shader (shown whole); its own red stretch at the end of its arc.
// The parts are the test's own copy of the export of game 1.4.3's PaStaminaGauge_00 and PaExtraStaminaGauge_00
// (iconparts.py, 2026-12-19; the pictures these checks look at, their materials left out); where cache/ holds the real
// export (this PC), the checks run on that too.
//
//   node spike/test_staminafx.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts, loadScript } = require('./jskit');
const fs = require('fs');
const path = require('path');

const COPY = {"PaStaminaGauge_00":{"layers":[{"name":"P_BaseGaugeWhite_00","tex":"Stamina_00~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":0.0157,"color":[255,255,255,255],"black":[0,0,0,0],"blend":"normal","panes":["P_BaseGaugeWhite_00","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true],"reach":[["P_BaseGaugeWhite_00",0.0157],["N_Base_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_BaseGaugeWhite_01","tex":"Stamina_01~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":0.0157,"color":[255,255,255,255],"black":[0,0,0,0],"blend":"normal","panes":["P_BaseGaugeWhite_01","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true],"reach":[["P_BaseGaugeWhite_01",0.0157],["N_Base_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_BaseGaugeWhite_02","tex":"Stamina_02~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":0.0157,"color":[255,255,255,255],"black":[0,0,0,0],"blend":"normal","panes":["P_BaseGaugeWhite_02","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true],"reach":[["P_BaseGaugeWhite_02",0.0157],["N_Base_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_BaseGauge_00","tex":"Stamina_00~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":0.7843,"color":[0,0,0,255],"black":[0,0,0,0],"blend":"normal","panes":["P_BaseGauge_00","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true],"reach":[["P_BaseGauge_00",0.7843],["N_Base_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_BaseGauge_01","tex":"Stamina_01~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":0.7843,"color":[0,0,0,255],"black":[0,0,0,0],"blend":"normal","panes":["P_BaseGauge_01","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true],"reach":[["P_BaseGauge_01",0.7843],["N_Base_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_BaseGauge_02","tex":"Stamina_02~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":0.7843,"color":[0,0,0,255],"black":[0,0,0,0],"blend":"normal","panes":["P_BaseGauge_02","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true],"reach":[["P_BaseGauge_02",0.7843],["N_Base_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,1.0],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeMain_00","tex":"Stamina_00~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[0,227,26,255],"black":[0,227,26,0],"blend":"normal","panes":["P_GaugeMain_00","N_Main_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,true,false,true,true],"reach":[["P_GaugeMain_00",1.0],["N_Main_00",1.0],["N_Gauge_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[2.0,0.0],"__CUS_Vec2_1":[0.0,0.66],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeMain_01","tex":"Stamina_01~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[0,227,26,255],"black":[0,227,26,0],"blend":"normal","panes":["P_GaugeMain_01","N_Main_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,true,false,true,true],"reach":[["P_GaugeMain_01",1.0],["N_Main_00",1.0],["N_Gauge_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[2.0,0.0],"__CUS_Vec2_1":[0.0,0.01],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeMain_02","tex":"Stamina_02~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[0,227,26,255],"black":[0,227,26,0],"blend":"normal","panes":["P_GaugeMain_02","N_Main_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,true,false,true,true],"reach":[["P_GaugeMain_02",1.0],["N_Main_00",1.0],["N_Gauge_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,0.01],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeSpeed_00","tex":"Stamina_00~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[242,0,0,255],"black":[0,0,0,0],"blend":"normal","panes":["P_GaugeSpeed_00","N_Speed_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[false,false,false,true,true],"reach":[["P_GaugeSpeed_00",1.0],["N_Speed_00",1.0],["N_Gauge_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[0.0,0.0],"__CUS_Vec2_1":[-2.0,2.0],"__CUS_Vec2_2":[2.0,0.0],"__CUS_Vec2_3":[-2.0,2.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeSpeed_01","tex":"Stamina_01~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[242,0,0,255],"black":[0,0,0,0],"blend":"normal","panes":["P_GaugeSpeed_01","N_Speed_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[false,false,false,true,true],"reach":[["P_GaugeSpeed_01",1.0],["N_Speed_00",1.0],["N_Gauge_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[0.0,0.0],"__CUS_Vec2_1":[-2.0,2.0],"__CUS_Vec2_2":[2.0,0.0],"__CUS_Vec2_3":[-2.0,2.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeSpeed_02","tex":"Stamina_02~d","x":0.0,"y":0.0,"w":82.0,"h":82.0,"alpha":1.0,"color":[242,0,0,255],"black":[0,0,0,0],"blend":"normal","panes":["P_GaugeSpeed_02","N_Speed_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[false,false,false,true,true],"reach":[["P_GaugeSpeed_02",1.0],["N_Speed_00",1.0],["N_Gauge_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[0.0,0.0],"__CUS_Vec2_1":[-2.0,2.0],"__CUS_Vec2_2":[1.0,0.0],"__CUS_Vec2_3":[-2.0,2.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeGlow_00","tex":"StaminaGlow_00~d","x":0.0,"y":0.0,"w":120.0,"h":120.0,"alpha":0.0,"color":[255,255,255,255],"black":[0,0,0,0],"blend":"normal","panes":["P_GaugeGlow_00","N_Glow_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,true,false,true,true],"reach":[["P_GaugeGlow_00",1.0],["N_Glow_00",0.0],["N_Gauge_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[2.0,0.0],"__CUS_Vec2_1":[0.0,0.66],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeGlow_01","tex":"StaminaGlow_01~d","x":0.0,"y":0.0,"w":120.0,"h":120.0,"alpha":0.0,"color":[255,255,255,255],"black":[0,0,0,0],"blend":"normal","panes":["P_GaugeGlow_01","N_Glow_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,true,false,true,true],"reach":[["P_GaugeGlow_01",1.0],["N_Glow_00",0.0],["N_Gauge_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[2.0,0.0],"__CUS_Vec2_1":[0.0,0.01],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeGlow_02","tex":"StaminaGlow_02~d","x":0.0,"y":0.0,"w":120.0,"h":120.0,"alpha":0.0,"color":[255,255,255,255],"black":[0,0,0,0],"blend":"normal","panes":["P_GaugeGlow_02","N_Glow_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,true,false,true,true],"reach":[["P_GaugeGlow_02",1.0],["N_Glow_00",0.0],["N_Gauge_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[1.0,0.0],"__CUS_Vec2_1":[0.0,0.01],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}}],"states":{"IsRecovering":[{"P_GaugeMain_00":{"vis":{"N_Main_00":true}},"P_GaugeMain_01":{"vis":{"N_Main_00":true}},"P_GaugeMain_02":{"vis":{"N_Main_00":true}}},{"P_GaugeMain_00":{"vis":{"N_Main_00":false}},"P_GaugeMain_01":{"vis":{"N_Main_00":false}},"P_GaugeMain_02":{"vis":{"N_Main_00":false}}}]},"loop":{"length":60,"curves":{"P_GaugeSpeed_00":{"color0":[[0.0,255.0,-2.6],[5.0,242.0,0.0],[10.0,255.0,2.6]],"color1":[[0.0,34.0,0.0],[5.0,73.0,0.0],[9.999,34.0,0.0],[10.0,34.0,0.0],[15.0,73.0,0.0],[19.999,34.0,0.0],[20.0,34.0,0.0],[25.0,73.0,0.0],[29.999,34.0,0.0],[30.0,34.0,0.0],[35.0,73.0,0.0],[39.999,34.0,0.0],[40.0,34.0,0.0],[45.0,73.0,0.0],[49.999,34.0,0.0],[50.0,34.0,0.0],[55.0,73.0,0.0],[60.0,34.0,0.0]],"color2":[[0.0,9.0,0.0],[5.0,73.0,0.0],[9.999,9.0,0.0],[10.0,9.0,0.0],[15.0,73.0,0.0],[19.999,9.0,0.0],[20.0,9.0,0.0],[25.0,73.0,0.0],[29.999,9.0,0.0],[30.0,9.0,0.0],[35.0,73.0,0.0],[39.999,9.0,0.0],[40.0,9.0,0.0],[45.0,73.0,0.0],[49.999,9.0,0.0],[50.0,9.0,0.0],[55.0,73.0,0.0],[60.0,9.0,0.0]],"color3":[[0.0,255.0,0.0]]},"P_GaugeSpeed_01":{"color0":[[0.0,255.0,-2.6],[5.0,242.0,0.0],[10.0,255.0,2.6]],"color1":[[0.0,34.0,0.0],[5.0,73.0,0.0],[9.999,34.0,0.0],[10.0,34.0,0.0],[15.0,73.0,0.0],[19.999,34.0,0.0],[20.0,34.0,0.0],[25.0,73.0,0.0],[29.999,34.0,0.0],[30.0,34.0,0.0],[35.0,73.0,0.0],[39.999,34.0,0.0],[40.0,34.0,0.0],[45.0,73.0,0.0],[49.999,34.0,0.0],[50.0,34.0,0.0],[55.0,73.0,0.0],[60.0,34.0,0.0]],"color2":[[0.0,9.0,0.0],[5.0,73.0,0.0],[9.999,9.0,0.0],[10.0,9.0,0.0],[15.0,73.0,0.0],[19.999,9.0,0.0],[20.0,9.0,0.0],[25.0,73.0,0.0],[29.999,9.0,0.0],[30.0,9.0,0.0],[35.0,73.0,0.0],[39.999,9.0,0.0],[40.0,9.0,0.0],[45.0,73.0,0.0],[49.999,9.0,0.0],[50.0,9.0,0.0],[55.0,73.0,0.0],[60.0,9.0,0.0]],"color3":[[0.0,255.0,0.0]]},"P_GaugeSpeed_02":{"color0":[[0.0,255.0,-2.6],[5.0,242.0,0.0],[10.0,255.0,2.6]],"color1":[[0.0,34.0,0.0],[5.0,73.0,0.0],[9.999,34.0,0.0],[10.0,34.0,0.0],[15.0,73.0,0.0],[19.999,34.0,0.0],[20.0,34.0,0.0],[25.0,73.0,0.0],[29.999,34.0,0.0],[30.0,34.0,0.0],[35.0,73.0,0.0],[39.999,34.0,0.0],[40.0,34.0,0.0],[45.0,73.0,0.0],[49.999,34.0,0.0],[50.0,34.0,0.0],[55.0,73.0,0.0],[60.0,34.0,0.0]],"color2":[[0.0,9.0,0.0],[5.0,73.0,0.0],[9.999,9.0,0.0],[10.0,9.0,0.0],[15.0,73.0,0.0],[19.999,9.0,0.0],[20.0,9.0,0.0],[25.0,73.0,0.0],[29.999,9.0,0.0],[30.0,9.0,0.0],[35.0,73.0,0.0],[39.999,9.0,0.0],[40.0,9.0,0.0],[45.0,73.0,0.0],[49.999,9.0,0.0],[50.0,9.0,0.0],[55.0,73.0,0.0],[60.0,9.0,0.0]],"color3":[[0.0,255.0,0.0]]}}},"curves":{"Gauge":{"length":300,"layers":{"P_GaugeMain_00":{"black0":[[1.0,242.0,0.0],[11.0,242.0,0.0],[11.0,0.0,0.0]],"black1":[[1.0,0.0,0.0],[11.0,0.0,0.0],[11.0,227.0,0.0]],"black2":[[1.0,0.0,0.0],[11.0,0.0,0.0],[11.0,26.0,0.0]],"color0":[[0.0,242.0,0.0],[11.0,242.0,0.0],[11.0,0.0,0.0]],"color1":[[0.0,0.0,0.0],[11.0,0.0,0.0],[11.0,227.0,0.0]],"color2":[[0.0,0.0,0.0],[11.0,0.0,0.0],[11.0,26.0,0.0]],"user:__CUS_Vec2_0:0":[[0.0,0.01,0.0],[1.0,0.01,0.0],[1.0,0.01,0.01],[200.0,2.0,0.01]]},"P_GaugeMain_01":{"black0":[[1.0,242.0,0.0],[11.0,242.0,0.0],[11.0,0.0,0.0]],"black1":[[1.0,0.0,0.0],[11.0,0.0,0.0],[11.0,227.0,0.0]],"black2":[[1.0,0.0,0.0],[11.0,0.0,0.0],[11.0,26.0,0.0]],"color0":[[0.0,242.0,0.0],[11.0,242.0,0.0],[11.0,0.0,0.0]],"color1":[[0.0,0.0,0.0],[11.0,0.0,0.0],[11.0,227.0,0.0]],"color2":[[0.0,0.0,0.0],[11.0,0.0,0.0],[11.0,26.0,0.0]],"user:__CUS_Vec2_0:0":[[100.0,0.0,0.01],[300.0,2.0,0.01]]},"P_GaugeMain_02":{"black0":[[1.0,242.0,0.0],[11.0,242.0,0.0],[11.0,0.0,0.0]],"black1":[[1.0,0.0,0.0],[11.0,0.0,0.0],[11.0,227.0,0.0]],"black2":[[1.0,0.0,0.0],[11.0,0.0,0.0],[11.0,26.0,0.0]],"color0":[[0.0,242.0,0.0],[11.0,242.0,0.0],[11.0,0.0,0.0]],"color1":[[0.0,0.0,0.0],[11.0,0.0,0.0],[11.0,227.0,0.0]],"color2":[[0.0,0.0,0.0],[11.0,0.0,0.0],[11.0,26.0,0.0]],"user:__CUS_Vec2_0:0":[[200.0,0.0,0.01],[400.0,2.0,0.01]]},"P_GaugeGlow_02":{"user:__CUS_Vec2_0:0":[[200.0,0.0,0.01],[400.0,2.0,0.01]]},"P_GaugeGlow_01":{"user:__CUS_Vec2_0:0":[[100.0,0.0,0.01],[300.0,2.0,0.01]]},"P_GaugeGlow_00":{"user:__CUS_Vec2_0:0":[[0.0,0.01,0.0],[1.0,0.01,0.0],[1.0,0.01,0.01],[200.0,2.0,0.01]]},"P_GaugeSpeed_00":{"user:__CUS_Vec2_2:0":[[0.0,0.01,0.0],[1.0,0.01,0.0],[1.0,0.01,0.01],[200.0,2.0,0.01]]},"P_GaugeSpeed_01":{"user:__CUS_Vec2_2:0":[[0.0,-1.0,0.01],[300.0,2.0,0.01]]},"P_GaugeSpeed_02":{"user:__CUS_Vec2_2:0":[[100.0,-1.0,0.01],[400.0,2.0,0.01]]}},"panes":{"N_Gauge_00":{"vis":[[0.0,0],[0.01,1]]}}},"GaugeMax":{"length":300,"layers":{"P_BaseGauge_00":{"user:__CUS_Vec2_0:0":[[0.0,0.0,0.01],[100.0,1.0,0.01]]},"P_BaseGauge_01":{"user:__CUS_Vec2_0:0":[[100.0,0.0,0.01],[200.0,1.0,0.01]]},"P_BaseGauge_02":{"user:__CUS_Vec2_0:0":[[200.0,0.0,0.01],[300.0,1.0,0.01]]},"P_BaseGaugeWhite_02":{"user:__CUS_Vec2_0:0":[[200.0,0.0,0.01],[300.0,1.0,0.01]]},"P_BaseGaugeWhite_01":{"user:__CUS_Vec2_0:0":[[100.0,0.0,0.01],[200.0,1.0,0.01]]},"P_BaseGaugeWhite_00":{"user:__CUS_Vec2_0:0":[[0.0,0.0,0.01],[100.0,1.0,0.01]]}},"panes":{"N_Base_00":{"vis":[[0.0,0],[1.0,1]]}}},"GaugeCharge":{"length":300,"layers":{"P_GaugeMain_00":{"user:__CUS_Vec2_1:1":[[0.01,0.02,0.0],[1.0,0.02,0.0],[1.0,0.02,0.01],[100.0,1.01,0.01]]},"P_GaugeMain_01":{"user:__CUS_Vec2_1:1":[[100.0,0.01,0.01],[200.0,1.01,0.01]]},"P_GaugeMain_02":{"user:__CUS_Vec2_1:1":[[200.0,0.01,0.01],[300.0,1.01,0.01]]},"P_GaugeGlow_02":{"user:__CUS_Vec2_1:1":[[200.0,0.01,0.01],[300.0,1.01,0.01]]},"P_GaugeGlow_01":{"user:__CUS_Vec2_1:1":[[100.0,0.01,0.01],[200.0,1.01,0.01]]},"P_GaugeGlow_00":{"user:__CUS_Vec2_1:1":[[0.0,0.02,0.0],[1.0,0.02,0.0],[1.0,0.02,0.01],[100.0,1.01,0.01]]}},"panes":{}},"GaugeSpeed":{"length":50,"layers":{"P_GaugeMain_00":{"user:__CUS_Vec2_0:1":[[0.0,0.0,0.01],[100.0,1.0,0.01]]},"P_GaugeMain_01":{"user:__CUS_Vec2_0:1":[[0.0,0.0,0.01],[100.0,1.0,0.01]]},"P_GaugeMain_02":{"user:__CUS_Vec2_0:1":[[0.0,0.0,0.01],[100.0,1.0,0.01]]},"P_GaugeSpeed_00":{"user:__CUS_Vec2_0:0":[[0.0,0.004,0.01],[100.0,1.004,0.01]],"user:__CUS_Vec2_2:1":[[0.0,0.004,0.01],[100.0,1.004,0.01]]},"P_GaugeSpeed_01":{"user:__CUS_Vec2_0:0":[[0.0,0.004,0.01],[100.0,1.004,0.01]],"user:__CUS_Vec2_2:1":[[0.0,0.004,0.01],[100.0,1.004,0.01]]},"P_GaugeSpeed_02":{"user:__CUS_Vec2_0:0":[[0.0,0.004,0.01],[100.0,1.004,0.01]],"user:__CUS_Vec2_2:1":[[0.0,0.004,0.01],[100.0,1.004,0.01]]}},"panes":{"N_Speed_00":{"vis":[[0.0,0],[1.0,1]]},"P_GaugeSpeed_00":{"vis":[[0.0,0],[1.0,1]]},"P_GaugeSpeed_01":{"vis":[[0.0,0],[1.0,1]]},"P_GaugeSpeed_02":{"vis":[[0.0,0],[1.0,1]]}}},"GaugeFull":{"length":10,"layers":{},"panes":{"N_Glow_00":{"alpha":[[0.0,1.0,0.0],[10.0,0.0,-0.238284]]}}}},"lengths":{"Born":70}},"PaExtraStaminaGauge_00":{"layers":[{"name":"P_BaseLWhite_00","tex":"StaminaiEx_00~s","x":0.0,"y":0.0,"w":38.0,"h":38.0,"alpha":0.0157,"color":[255,255,255,255],"black":[0,0,0,0],"blend":"normal","panes":["P_BaseLWhite_00","N_BasePattern_00","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true,true],"reach":[["P_BaseLWhite_00",0.0157],["N_BasePattern_00",1.0],["N_Base_00",1.0],["N_InOut_00",1.0]]},{"name":"P_BaseRWhite_00","tex":"StaminaiEx_00~s","x":38.0,"y":0.0,"w":38.0,"h":38.0,"alpha":0.0157,"color":[255,255,255,255],"black":[0,0,0,0],"blend":"normal","panes":["P_BaseRWhite_00","N_BasePattern_00","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true,true],"reach":[["P_BaseRWhite_00",0.0157],["N_BasePattern_00",1.0],["N_Base_00",1.0],["N_InOut_00",1.0]]},{"name":"P_BaseL_00","tex":"StaminaiEx_00~s","x":0.0,"y":0.0,"w":38.0,"h":38.0,"alpha":0.7843,"color":[0,0,0,255],"black":[0,0,0,0],"blend":"normal","panes":["P_BaseL_00","N_BasePattern_00","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true,true],"reach":[["P_BaseL_00",0.7843],["N_BasePattern_00",1.0],["N_Base_00",1.0],["N_InOut_00",1.0]]},{"name":"P_BaseR_00","tex":"StaminaiEx_00~s","x":38.0,"y":0.0,"w":38.0,"h":38.0,"alpha":0.7843,"color":[0,0,0,255],"black":[0,0,0,0],"blend":"normal","panes":["P_BaseR_00","N_BasePattern_00","N_Base_00","N_InOut_00","RootPane"],"shown":[true,true,true,true,true],"reach":[["P_BaseR_00",0.7843],["N_BasePattern_00",1.0],["N_Base_00",1.0],["N_InOut_00",1.0]]},{"name":"P_BaseLWhite_01","tex":"StaminaiEx_00~s","x":-38.0,"y":0.0,"w":38.0,"h":38.0,"alpha":0.0157,"color":[255,255,255,255],"black":[0,0,0,0],"blend":"normal","panes":["P_BaseLWhite_01","N_BasePattern_01","N_Base_00","N_InOut_00","RootPane"],"shown":[true,false,true,true,true],"reach":[["P_BaseLWhite_01",0.0157],["N_BasePattern_01",1.0],["N_Base_00",1.0],["N_InOut_00",1.0]]},{"name":"P_BaseRWhite_01","tex":"StaminaiEx_00~s","x":0.0,"y":0.0,"w":38.0,"h":38.0,"alpha":0.0157,"color":[255,255,255,255],"black":[0,0,0,0],"blend":"normal","panes":["P_BaseRWhite_01","N_BasePattern_01","N_Base_00","N_InOut_00","RootPane"],"shown":[true,false,true,true,true],"reach":[["P_BaseRWhite_01",0.0157],["N_BasePattern_01",1.0],["N_Base_00",1.0],["N_InOut_00",1.0]]},{"name":"P_BaseL_01","tex":"StaminaiEx_00~s","x":-38.0,"y":0.0,"w":38.0,"h":38.0,"alpha":0.7843,"color":[0,0,0,255],"black":[0,0,0,0],"blend":"normal","panes":["P_BaseL_01","N_BasePattern_01","N_Base_00","N_InOut_00","RootPane"],"shown":[true,false,true,true,true],"reach":[["P_BaseL_01",0.7843],["N_BasePattern_01",1.0],["N_Base_00",1.0],["N_InOut_00",1.0]]},{"name":"P_BaseR_01","tex":"StaminaiEx_00~s","x":0.0,"y":0.0,"w":38.0,"h":38.0,"alpha":0.7843,"color":[0,0,0,255],"black":[0,0,0,0],"blend":"normal","panes":["P_BaseR_01","N_BasePattern_01","N_Base_00","N_InOut_00","RootPane"],"shown":[true,false,true,true,true],"reach":[["P_BaseR_01",0.7843],["N_BasePattern_01",1.0],["N_Base_00",1.0],["N_InOut_00",1.0]]},{"name":"P_GaugeMainL_00","tex":"StaminaiEx_00~s","x":0.0,"y":0.0,"w":38.0,"h":38.0,"alpha":1.0,"color":[240,240,12,255],"black":[0,0,0,0],"blend":"normal","panes":["P_GaugeMainL_00","N_GaugeMainPattern_00","N_GaugeMain_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,true,true,true,true,true],"reach":[["P_GaugeMainL_00",1.0],["N_GaugeMainPattern_00",1.0],["N_GaugeMain_00",1.0],["N_Gauge_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[2.0,0.5],"__CUS_Vec2_1":[0.0,1.01],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeMainR_00","tex":"StaminaiEx_00~s","x":38.0,"y":0.0,"w":38.0,"h":38.0,"alpha":1.0,"color":[240,240,12,255],"black":[0,0,0,0],"blend":"normal","panes":["P_GaugeMainR_00","N_GaugeMainPattern_00","N_GaugeMain_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,true,true,true,true,true],"reach":[["P_GaugeMainR_00",1.0],["N_GaugeMainPattern_00",1.0],["N_GaugeMain_00",1.0],["N_Gauge_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[1.0,0.5],"__CUS_Vec2_1":[0.0,1.01],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeMainL_01","tex":"StaminaiEx_00~s","x":-38.0,"y":0.0,"w":38.0,"h":38.0,"alpha":1.0,"color":[240,240,12,255],"black":[0,0,0,0],"blend":"normal","panes":["P_GaugeMainL_01","N_GaugeMainPattern_01","N_GaugeMain_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,false,true,true,true,true],"reach":[["P_GaugeMainL_01",1.0],["N_GaugeMainPattern_01",1.0],["N_GaugeMain_00",1.0],["N_Gauge_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[2.0,0.5],"__CUS_Vec2_1":[0.0,1.01],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeMainR_01","tex":"StaminaiEx_00~s","x":0.0,"y":0.0,"w":38.0,"h":38.0,"alpha":1.0,"color":[240,240,12,255],"black":[0,0,0,0],"blend":"normal","panes":["P_GaugeMainR_01","N_GaugeMainPattern_01","N_GaugeMain_00","N_Gauge_00","N_InOut_00","RootPane"],"shown":[true,false,true,true,true,true],"reach":[["P_GaugeMainR_01",1.0],["N_GaugeMainPattern_01",1.0],["N_GaugeMain_00",1.0],["N_Gauge_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[1.0,0.5],"__CUS_Vec2_1":[0.0,1.01],"__CUS_Vec2_2":[0.0,0.0],"__CUS_Vec2_3":[0.0,1.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeSpeedL_01","tex":"StaminaiEx_00~s","x":0.0,"y":0.0,"w":38.0,"h":38.0,"alpha":1.0,"color":[241,111,5,255],"black":[0,0,0,0],"blend":"normal","panes":["P_GaugeSpeedL_01","N_GaugeSpeedPattern_00","N_GaugeSpeed_00","N_InOut_00","RootPane"],"shown":[true,true,true,true,true],"reach":[["P_GaugeSpeedL_01",1.0],["N_GaugeSpeedPattern_00",1.0],["N_GaugeSpeed_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[0.5,0.0],"__CUS_Vec2_1":[-2.0,2.0],"__CUS_Vec2_2":[2.0,0.5],"__CUS_Vec2_3":[-2.0,2.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeSpeedR_01","tex":"StaminaiEx_00~s","x":38.0,"y":0.0,"w":38.0,"h":38.0,"alpha":1.0,"color":[241,111,5,255],"black":[0,0,0,0],"blend":"normal","panes":["P_GaugeSpeedR_01","N_GaugeSpeedPattern_00","N_GaugeSpeed_00","N_InOut_00","RootPane"],"shown":[true,true,true,true,true],"reach":[["P_GaugeSpeedR_01",1.0],["N_GaugeSpeedPattern_00",1.0],["N_GaugeSpeed_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[0.5,0.0],"__CUS_Vec2_1":[-2.0,2.0],"__CUS_Vec2_2":[1.0,0.5],"__CUS_Vec2_3":[-2.0,2.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeSpeedL_00","tex":"StaminaiEx_00~s","x":-38.0,"y":0.0,"w":38.0,"h":38.0,"alpha":1.0,"color":[241,111,5,255],"black":[0,0,0,0],"blend":"normal","panes":["P_GaugeSpeedL_00","N_GaugeSpeedPattern_01","N_GaugeSpeed_00","N_InOut_00","RootPane"],"shown":[true,false,true,true,true],"reach":[["P_GaugeSpeedL_00",1.0],["N_GaugeSpeedPattern_01",1.0],["N_GaugeSpeed_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[0.5,0.0],"__CUS_Vec2_1":[-2.0,2.0],"__CUS_Vec2_2":[2.0,0.5],"__CUS_Vec2_3":[-2.0,2.0],"__CUS_Float_0":[1.0]}},{"name":"P_GaugeSpeedR_00","tex":"StaminaiEx_00~s","x":0.0,"y":0.0,"w":38.0,"h":38.0,"alpha":1.0,"color":[241,111,5,255],"black":[0,0,0,0],"blend":"normal","panes":["P_GaugeSpeedR_00","N_GaugeSpeedPattern_01","N_GaugeSpeed_00","N_InOut_00","RootPane"],"shown":[true,false,true,true,true],"reach":[["P_GaugeSpeedR_00",1.0],["N_GaugeSpeedPattern_01",1.0],["N_GaugeSpeed_00",1.0],["N_InOut_00",1.0]],"user":{"__CUS_Vec2_0":[0.5,0.0],"__CUS_Vec2_1":[-2.0,2.0],"__CUS_Vec2_2":[1.0,0.5],"__CUS_Vec2_3":[-2.0,2.0],"__CUS_Float_0":[1.0]}}],"states":{"Pattern":[{"P_BaseLWhite_00":{"vis":{"N_BasePattern_00":true}},"P_BaseRWhite_00":{"vis":{"N_BasePattern_00":true}},"P_BaseL_00":{"vis":{"N_BasePattern_00":true}},"P_BaseR_00":{"vis":{"N_BasePattern_00":true}},"P_BaseLWhite_01":{"vis":{"N_BasePattern_01":false}},"P_BaseRWhite_01":{"vis":{"N_BasePattern_01":false}},"P_BaseL_01":{"vis":{"N_BasePattern_01":false}},"P_BaseR_01":{"vis":{"N_BasePattern_01":false}},"P_GaugeMainL_00":{"vis":{"N_GaugeMainPattern_00":true}},"P_GaugeMainR_00":{"vis":{"N_GaugeMainPattern_00":true}},"P_GaugeMainL_01":{"vis":{"N_GaugeMainPattern_01":false}},"P_GaugeMainR_01":{"vis":{"N_GaugeMainPattern_01":false}},"P_GaugeSpeedL_01":{"vis":{"N_GaugeSpeedPattern_00":true}},"P_GaugeSpeedR_01":{"vis":{"N_GaugeSpeedPattern_00":true}},"P_GaugeSpeedL_00":{"vis":{"N_GaugeSpeedPattern_01":false}},"P_GaugeSpeedR_00":{"vis":{"N_GaugeSpeedPattern_01":false}}},{"P_BaseLWhite_00":{"vis":{"N_BasePattern_00":false}},"P_BaseRWhite_00":{"vis":{"N_BasePattern_00":false}},"P_BaseL_00":{"vis":{"N_BasePattern_00":false}},"P_BaseR_00":{"vis":{"N_BasePattern_00":false}},"P_BaseLWhite_01":{"vis":{"N_BasePattern_01":true}},"P_BaseRWhite_01":{"vis":{"N_BasePattern_01":true}},"P_BaseL_01":{"vis":{"N_BasePattern_01":true}},"P_BaseR_01":{"vis":{"N_BasePattern_01":true}},"P_GaugeMainL_00":{"vis":{"N_GaugeMainPattern_00":false}},"P_GaugeMainR_00":{"vis":{"N_GaugeMainPattern_00":false}},"P_GaugeMainL_01":{"vis":{"N_GaugeMainPattern_01":true}},"P_GaugeMainR_01":{"vis":{"N_GaugeMainPattern_01":true}},"P_GaugeSpeedL_01":{"vis":{"N_GaugeSpeedPattern_00":false}},"P_GaugeSpeedR_01":{"vis":{"N_GaugeSpeedPattern_00":false}},"P_GaugeSpeedL_00":{"vis":{"N_GaugeSpeedPattern_01":true}},"P_GaugeSpeedR_00":{"vis":{"N_GaugeSpeedPattern_01":true}}}]},"loop":{"length":10,"curves":{"P_GaugeSpeedL_01":{"color0":[[0.0,255.0,-2.8],[5.0,241.0,0.0],[10.0,255.0,2.8]],"color1":[[0.0,34.0,17.2],[5.0,120.0,0.0],[10.0,34.0,-17.2]],"color2":[[0.0,9.0,-0.6],[5.0,6.0,0.0],[10.0,9.0,0.6]],"color3":[[0.0,255.0,0.0]]},"P_GaugeSpeedR_01":{"color0":[[0.0,255.0,-2.8],[5.0,241.0,0.0],[10.0,255.0,2.8]],"color1":[[0.0,34.0,17.2],[5.0,120.0,0.0],[10.0,34.0,-17.2]],"color2":[[0.0,9.0,-0.6],[5.0,6.0,0.0],[10.0,9.0,0.6]],"color3":[[0.0,255.0,0.0]]},"P_GaugeSpeedL_00":{"color0":[[0.0,255.0,-2.8],[5.0,241.0,0.0],[10.0,255.0,2.8]],"color1":[[0.0,34.0,17.2],[5.0,120.0,0.0],[10.0,34.0,-17.2]],"color2":[[0.0,9.0,-0.6],[5.0,6.0,0.0],[10.0,9.0,0.6]],"color3":[[0.0,255.0,0.0]]},"P_GaugeSpeedR_00":{"color0":[[0.0,255.0,-2.8],[5.0,241.0,0.0],[10.0,255.0,2.8]],"color1":[[0.0,34.0,17.2],[5.0,120.0,0.0],[10.0,34.0,-17.2]],"color2":[[0.0,9.0,-0.6],[5.0,6.0,0.0],[10.0,9.0,0.6]],"color3":[[0.0,255.0,0.0]]}}},"curves":{"Gauge":{"length":200,"layers":{"P_BaseL_01":{"dx":[[100.0,38.0,0.0],[100.01,38.0,0.0],[100.01,0.0,0.0]]},"P_GaugeMainL_01":{"dx":[[100.0,38.0,0.0],[100.01,38.0,0.0],[100.01,0.0,0.0]],"user:__CUS_Vec2_0:0":[[0.0,0.01,0.0],[1.0,0.01,0.0],[1.0,0.01,0.01],[200.0,2.0,0.01]]},"P_GaugeSpeedL_00":{"dx":[[100.0,38.0,0.0],[100.01,38.0,0.0],[100.01,0.0,0.0]],"user:__CUS_Vec2_2:0":[[-100.0,-1.0,0.01],[200.0,2.0,0.01]]},"P_BaseLWhite_01":{"dx":[[100.0,38.0,0.0],[100.01,38.0,0.0],[100.01,0.0,0.0]]},"P_GaugeMainR_00":{"user:__CUS_Vec2_0:0":[[100.0,0.01,0.0],[101.0,0.01,0.0],[101.0,0.01,0.01],[200.0,1.0,0.01]]},"P_GaugeMainL_00":{"user:__CUS_Vec2_0:0":[[0.0,0.01,0.0],[1.0,0.01,0.0],[1.0,0.01,0.01],[200.0,2.0,0.01]]},"P_GaugeMainR_01":{"user:__CUS_Vec2_0:0":[[100.0,0.01,0.0],[101.0,0.01,0.0],[101.0,0.01,0.01],[200.0,1.0,0.01]]},"P_GaugeSpeedL_01":{"user:__CUS_Vec2_2:0":[[-100.0,-1.0,0.01],[200.0,2.0,0.01]]},"P_GaugeSpeedR_01":{"user:__CUS_Vec2_2:0":[[0.0,-1.0,0.01],[300.0,2.0,0.01]]},"P_GaugeSpeedR_00":{"user:__CUS_Vec2_2:0":[[0.0,-1.0,0.01],[300.0,2.0,0.01]]}},"panes":{"P_BaseL_01":{"vis":[[0.0,0],[0.01,1]]},"P_GaugeMainL_01":{"vis":[[0.0,0],[0.01,1]]},"P_BaseLWhite_01":{"vis":[[0.0,0],[0.01,1]]},"P_BaseL_00":{"vis":[[0.0,0],[0.01,1]]},"P_BaseR_00":{"vis":[[100.0,0],[100.01,1]]},"P_BaseR_01":{"vis":[[100.0,0],[100.01,1]]},"P_GaugeMainR_00":{"vis":[[100.0,0],[100.01,1]]},"P_GaugeMainL_00":{"vis":[[0.0,0],[0.01,1]]},"P_GaugeMainR_01":{"vis":[[100.0,0],[100.01,1]]},"P_BaseLWhite_00":{"vis":[[0.0,0],[0.01,1]]},"P_BaseRWhite_00":{"vis":[[100.0,0],[100.01,1]]},"P_BaseRWhite_01":{"vis":[[100.0,0],[100.01,1]]}}},"GaugeCharge":{"length":200,"layers":{"P_GaugeMainR_00":{"user:__CUS_Vec2_1:1":[[100.0,0.01,0.01],[200.0,1.01,0.01]]},"P_GaugeMainL_00":{"user:__CUS_Vec2_1:1":[[0.0,0.01,0.01],[100.0,1.01,0.01]]},"P_GaugeMainR_01":{"user:__CUS_Vec2_1:1":[[100.0,0.01,0.01],[200.0,1.01,0.01]]},"P_GaugeMainL_01":{"user:__CUS_Vec2_1:1":[[0.0,0.01,0.01],[100.0,1.01,0.01]]}},"panes":{}},"GaugeSpeed":{"length":50,"layers":{"P_GaugeMainR_00":{"user:__CUS_Vec2_0:1":[[0.0,0.0,0.01],[50.0,0.5,0.01]]},"P_GaugeMainL_00":{"user:__CUS_Vec2_0:1":[[0.0,0.0,0.01],[50.0,0.5,0.01]]},"P_GaugeMainR_01":{"user:__CUS_Vec2_0:1":[[0.0,0.0,0.01],[50.0,0.5,0.01]]},"P_GaugeMainL_01":{"user:__CUS_Vec2_0:1":[[0.0,0.0,0.01],[50.0,0.5,0.01]]},"P_GaugeSpeedL_01":{"user:__CUS_Vec2_0:0":[[0.0,0.004,0.01],[100.0,1.004,0.01]],"user:__CUS_Vec2_2:1":[[0.0,0.004,0.01],[100.0,1.004,0.01]]},"P_GaugeSpeedR_01":{"user:__CUS_Vec2_0:0":[[0.0,0.004,0.01],[100.0,1.004,0.01]],"user:__CUS_Vec2_2:1":[[0.0,0.004,0.01],[100.0,1.004,0.01]]},"P_GaugeSpeedL_00":{"user:__CUS_Vec2_0:0":[[0.0,0.004,0.01],[100.0,1.004,0.01]],"user:__CUS_Vec2_2:1":[[0.0,0.004,0.01],[100.0,1.004,0.01]]},"P_GaugeSpeedR_00":{"user:__CUS_Vec2_0:0":[[0.0,0.004,0.01],[100.0,1.004,0.01]],"user:__CUS_Vec2_2:1":[[0.0,0.004,0.01],[100.0,1.004,0.01]]}},"panes":{"P_GaugeSpeedL_01":{"vis":[[0.0,0],[1.0,1]]},"P_GaugeSpeedR_01":{"vis":[[0.0,0],[1.0,1]]},"P_GaugeSpeedL_00":{"vis":[[0.0,0],[1.0,1]]},"P_GaugeSpeedR_00":{"vis":[[0.0,0],[1.0,1]]}}}},"at":[-60.0,0.0]}};

const enc = (l) => Math.round(255 * (l <= 0.0031308 ? 12.92 * l : 1.055 * l ** (1 / 2.4) - 0.055));
const { curveAt } = loadParts(['images.js'], ['curveAt']);
const S = loadScript('stamina.js', { curveAt, toSRGB: (l) => enc(Math.min(1, Math.max(0, l))), UI_FPS: 30, Uint8ClampedArray, PARTS: {} });

// The red stretch's frame, from the code's rule.
check('a sprint: 300 a second at scale 0.25 (120 frames a second) is 7.5', Math.abs(S.gaugeSpeed(300, 0.25) - 7.5) < 1e-9, S.gaugeSpeed(300, 0.25));
check('... at 60 frames a second (0.5): the longest, 10', S.gaugeSpeed(300, 0.5) === 10, S.gaugeSpeed(300, 0.5));
check('... a slow fall: at least 1.4', Math.abs(S.gaugeSpeed(10, 0.25) - 1.4) < 1e-9, S.gaugeSpeed(10, 0.25));
check('... no fall, a rise or no frame length: none',
      [S.gaugeSpeed(0, 0.25), S.gaugeSpeed(-40, 0.25), S.gaugeSpeed(300, null), S.gaugeSpeed(300, 0), S.gaugeSpeed(undefined, 0.25)]
        .every((g) => g === 0));

const sets = [['copy', COPY]];
// (the app's data folder: TOTK_NOTES_DATA as totkfmt.DATA takes it, else cache/)
const real = path.join(process.env.TOTK_NOTES_DATA || path.join(__dirname, '..', 'cache'), 'icon_parts.json');
const built = fs.existsSync(real) ? JSON.parse(fs.readFileSync(real, 'utf8')) : null;
if (built && built.PaExtraStaminaGauge_00 && built.PaStaminaGauge_00 && built.PaStaminaGauge_00.curves.GaugeFull) sets.push(['cache', built]);
else console.log(`SKIP  the real export (${real}: ${built ? 'built before the extra wheels; ui step 6 rebuilds it' : 'not built here'})`);
const shows = (L, f) => L.visible && L.alpha > 0.002 && (L.arc ? S.gaugeAt(L.arc, f) > 0.5 : true);
const colour = (L, rgb) => L.color.slice(0, 3).every((c, i) => Math.abs(c - rgb[i]) < 0.5);
const byName = (list) => Object.fromEntries(list.map((L) => [L.layer.name, L]));

for (const [which, P] of sets) {
  const M = P.PaStaminaGauge_00, X = P.PaExtraStaminaGauge_00;
  const t = (name) => `${which}: ${name}`;
  const main = (now, max, fx, loop = 0) => byName(S.staminaLooks(M, now, max, false, loop, fx));
  const extra = (value, pattern, speed = 0, loop = 0) => byName(S.gaugeLooks(X, S.extraFrames(X, value, pattern, speed), loop));

  // The red stretch on the main wheel: 1,800 of 3,000 falling, GaugeSpeed 7.5.
  let w = main(1800, 3000, { speed: 7.5 });
  check(t('stretch 7.5 at 1,800: the green second wheel ends 0.075 earlier, at 0.725'),
        shows(w.P_GaugeMain_01, 0.71) && !shows(w.P_GaugeMain_01, 0.74), w.P_GaugeMain_01.arc);
  check(t('... the red from 0.721 to 0.80'), shows(w.P_GaugeSpeed_01, 0.73) && shows(w.P_GaugeSpeed_01, 0.79)
        && !shows(w.P_GaugeSpeed_01, 0.715) && !shows(w.P_GaugeSpeed_01, 0.81), w.P_GaugeSpeed_01.arc);
  check(t('... no red on the full first wheel nor the empty third'),
        ![0.05, 0.5, 0.95].some((f) => shows(w.P_GaugeSpeed_00, f) || shows(w.P_GaugeSpeed_02, f)));
  check(t('... red (255, 34, 9) at the Loop\'s frame 0'), colour(w.P_GaugeSpeed_01, [255, 34, 9]), w.P_GaugeSpeed_01.color);
  check(t('... (242, 73, 73) at its frame 5 (a pulse every 10 frames)'), colour(main(1800, 3000, { speed: 7.5 }, 5).P_GaugeSpeed_01, [242, 73, 73]),
        main(1800, 3000, { speed: 7.5 }, 5).P_GaugeSpeed_01.color);
  w = main(1800, 3000, {});
  check(t('no fall: no red, the green to 0.80'), !shows(w.P_GaugeSpeed_01, 0.79) && shows(w.P_GaugeMain_01, 0.79));
  w = main(1800, 3000, { speed: 10 });
  check(t('stretch 10: the red from 0.696 (softened to 0.704)'), shows(w.P_GaugeSpeed_01, 0.706) && !shows(w.P_GaugeSpeed_01, 0.69)
        && !shows(w.P_GaugeMain_01, 0.705), w.P_GaugeSpeed_01.arc);

  // The flash.
  const glows = ['P_GaugeGlow_00', 'P_GaugeGlow_01', 'P_GaugeGlow_02'];
  w = main(3000, 3000, { full: 0 });
  check(t('the flash\'s first frame: the three glows opaque, all round'), glows.every((n) => Math.abs(w[n].alpha - 1) < 1e-6
        && [0.05, 0.5, 0.95].every((f) => shows(w[n], f))), glows.map((n) => w[n].alpha));
  check(t('... 120 layout pixels across (the rings 82)'), glows.every((n) => w[n].layer.w === 120) && w.P_GaugeMain_00.layer.w === 82);
  const a5 = main(3000, 3000, { full: 5 }).P_GaugeGlow_01.alpha;
  check(t('... fading: at frame 5 between 0.5 and 1 (its keys: 1 to 0 with the slope at the end)'), a5 > 0.5 && a5 < 1, a5);
  check(t('... gone at frame 10, and when it does not play'), [main(3000, 3000, { full: 10 }), main(3000, 3000, {})]
        .every((v) => glows.every((n) => !(v[n].alpha > 0.002))));
  const two = main(2000, 3000, { full: 0 });
  check(t('... a glow shows the rings\' arcs: at 2,000 of 3,000 the third has none'),
        shows(two.P_GaugeGlow_01, 0.95) && !shows(two.P_GaugeGlow_02, 0.5));

  // The extra wheels.
  check(t('the extra wheels\' place: 60 left of the main wheel\'s centre (the HUD\'s layout)'), X.at && X.at[0] === -60 && X.at[1] === 0, X.at);
  let e = extra(200, 1);
  check(t('200 extra: one yellow wheel from 12 o\'clock to 0.2 of a turn'), shows(e.P_GaugeMainL_01, 0.15) && !shows(e.P_GaugeMainL_01, 0.25)
        && colour(e.P_GaugeMainL_01, [240, 240, 12]), [e.P_GaugeMainL_01.arc, e.P_GaugeMainL_01.color]);
  check(t('... at the place (its x 0), its dark ring whole behind it, no second wheel'), e.P_GaugeMainL_01.x === 0
        && shows(e.P_BaseL_01, 0.7) && e.P_BaseL_01.arc === null && e.P_BaseL_01.x === 0 && !e.P_GaugeMainR_01.visible && !e.P_BaseR_01.visible,
        [e.P_GaugeMainL_01.x, e.P_BaseL_01.x, e.P_GaugeMainR_01.visible]);
  check(t('... Pattern 0\'s pictures hidden in Pattern 1'), !e.P_GaugeMainL_00.visible && !e.P_BaseL_00.visible);
  e = extra(1500, 1);
  check(t('1,500 extra, Pattern 1: the first wheel full and 38 further left'), e.P_GaugeMainL_01.x === -38
        && [0.05, 0.5, 0.95].every((f) => shows(e.P_GaugeMainL_01, f)), [e.P_GaugeMainL_01.x, e.P_GaugeMainL_01.arc]);
  check(t('... the second at the place, to half a turn'), e.P_GaugeMainR_01.x === 0 && shows(e.P_GaugeMainR_01, 0.45)
        && !shows(e.P_GaugeMainR_01, 0.55) && shows(e.P_BaseR_01, 0.9), e.P_GaugeMainR_01.arc);
  e = extra(1500, 0);
  check(t('... Pattern 0: the first at the place, the second 38 to the right'), e.P_GaugeMainL_00.x === 0 && e.P_GaugeMainR_00.x === 38
        && !e.P_GaugeMainL_01.visible, [e.P_GaugeMainL_00.x, e.P_GaugeMainR_00.x]);
  check(t('the extra\'s Gauge: the extra / 10, at most 200 (the game\'s code: min(extra, 2,000) / 2,000 x 200)'),
        S.extraFrames(X, 1500, 1, 0).curves.Gauge === 150 && S.extraFrames(X, 2500, 1, 0).curves.Gauge === 200,
        [S.extraFrames(X, 1500, 1, 0).curves.Gauge, S.extraFrames(X, 2500, 1, 0).curves.Gauge]);
  e = extra(2500, 1);
  check(t('more than 2,000: two full wheels (the game\'s own cap)'), [0.05, 0.95].every((f) => shows(e.P_GaugeMainL_01, f) && shows(e.P_GaugeMainR_01, f)));
  e = extra(1500, 1, 7.5);
  check(t('the extra\'s red stretch: from 0.421 to 0.5 on the second wheel, the yellow to 0.425'), shows(e.P_GaugeSpeedR_00, 0.46)
        && !shows(e.P_GaugeSpeedR_00, 0.41) && !shows(e.P_GaugeSpeedR_00, 0.51) && shows(e.P_GaugeMainR_01, 0.41) && !shows(e.P_GaugeMainR_01, 0.43),
        [e.P_GaugeSpeedR_00.arc, e.P_GaugeMainR_01.arc]);
  check(t('... at the second wheel\'s place, pulsing: (255, 34, 9) at the Loop\'s frame 0, (241, 120, 6) at 5'),
        e.P_GaugeSpeedR_00.x === 0 && colour(e.P_GaugeSpeedR_00, [255, 34, 9]) && colour(extra(1500, 1, 7.5, 5).P_GaugeSpeedR_00, [241, 120, 6]),
        [e.P_GaugeSpeedR_00.x, e.P_GaugeSpeedR_00.color]);
  check(t('... none without a fall'), !extra(1500, 1, 0).P_GaugeSpeedR_00.visible);
}

// Pixels: the pictures made up as the game's are (rings at the main wheel's measured radii, the extra's ring at its own),
// the extra wheels drawn at their place over the main wheel's grid.
const R = [[10.1, 25.9], [28.8, 34.0], [36.7, 40.0]];
const disc = (side, r0, r1) => {
  const a = new Uint8Array(side * side);
  for (let y = 0; y < side; y++) for (let x = 0; x < side; x++) {
    const r = Math.hypot(x + 0.5 - side / 2, y + 0.5 - side / 2);
    a[y * side + x] = r >= r0 && r <= r1 ? 255 : 0;
  }
  return { w: side, h: side, a };
};
const texs = { 'Stamina_00~d': disc(82, ...R[0]), 'Stamina_01~d': disc(82, ...R[1]), 'Stamina_02~d': disc(82, ...R[2]),
               'StaminaGlow_00~d': disc(120, 5, 30), 'StaminaGlow_01~d': disc(120, 25, 40), 'StaminaGlow_02~d': disc(120, 35, 59),
               'StaminaiEx_00~s': disc(38, 12, 18) };
const M = COPY.PaStaminaGauge_00, X = COPY.PaExtraStaminaGauge_00;
const at = (p, lx, ly) => {           // the pixel at layout point (lx, ly) (y up)
  const x = Math.floor((lx - p.box[0]) * p.unit), y = Math.floor((p.box[1] - ly) * p.unit);
  return Array.from(p.data.slice(4 * (y * p.w + x), 4 * (y * p.w + x) + 4));
};
const near = (a, b) => a.every((v, i) => Math.abs(v - b[i]) <= 1);
const yellow = [enc(240 / 255), enc(240 / 255), enc(12 / 255), 255];
let p = S.staminaPixels(M, (n) => texs[n] || null, 1800, 3000, false, 0, { extra: { part: X, value: 1500, pattern: 1, speed: 0 } });
check('pixels with 1,500 extra: the grid from the first extra wheel\'s left edge (-117) to the main wheel\'s right (41)',
      p && p.w === 158 && p.h === 82 && p.box.join() === '-117,41,41,-41', p && [p.w, p.h, p.box]);
check('... room for all of it (the rings and the extra wheels)', p.room.join() === '-117,41,41,-41', p.room);
// The second extra wheel's ring at its place (centre -60), half a turn: yellow at 0.25 of a turn (to the left of 12
// o'clock: x = -60 - 15, y = 0), dark at 0.75 (x = -60 + 15).
const darkEx = (() => { const aw = 4 / 255, ab = 200 / 255, a = ab + aw * (1 - ab), c = (aw * (1 - ab)) / a; return [enc(c), enc(c), enc(c), Math.round(a * 255)]; })();
check('... the second extra wheel yellow to half a turn (left of its centre at -60)', near(at(p, -75.5, 0.5), yellow), at(p, -75.5, 0.5));
check('... and dark past it (right of its centre)', near(at(p, -44.5, 0.5), darkEx), [at(p, -44.5, 0.5), darkEx]);
check('... the first one, full, at -98', near(at(p, -98.5, 15.5), yellow) && near(at(p, -98.5, -15.5), yellow), at(p, -98.5, -15.5));
check('... the main wheel where it was (green just left of 12 o\'clock, the start of a turn)', near(at(p, -0.5, 30.5), [enc(0), enc(227 / 255), enc(26 / 255), 255]), at(p, -0.5, 30.5));
p = S.staminaPixels(M, (n) => texs[n] || null, 3000, 3000, false, 0, { fx: { full: 0 } });
check('the flash\'s first frame: the grid is the glow\'s 120, the room still the rings\' 82',
      p && p.w === 120 && p.box.join() === '-60,60,60,-60' && p.room.join() === '-41,41,41,-41', p && [p.w, p.box, p.room]);
check('... white over the rings', near(at(p, 0.5, 30.5), [255, 255, 255, 255]), at(p, 0.5, 30.5));
p = S.staminaPixels(M, (n) => texs[n] || null, 3000, 3000, false, 0, {});
check('no flash: the rings\' 82 alone', p && p.w === 82, p && p.w);
// The sums are kept in one buffer between drawings: the same wheel drawn before and after a larger drawing (the flash's
// glow, white where the rings' grid has nothing) is the same, pixel for pixel.
const before = Array.from(S.staminaPixels(M, (n) => texs[n] || null, 1800, 3000, false, 0, {}).data);
S.staminaPixels(M, (n) => texs[n] || null, 3000, 3000, false, 0, { fx: { full: 0 } });
const after = Array.from(S.staminaPixels(M, (n) => texs[n] || null, 1800, 3000, false, 0, {}).data);
check('the same wheel after a larger drawing: the same pixels (the kept buffer cleared)', before.length === after.length
      && before.every((v, i) => v === after[i]), before.filter((v, i) => v !== after[i]).length);
check('the extra\'s picture not loaded yet: nothing drawn (drawn at the next reading)',
      S.staminaPixels(M, (n) => (n === 'StaminaiEx_00~s' ? null : texs[n]), 1800, 3000, false, 0, { extra: { part: X, value: 200, pattern: 1 } }) === null);

// The card: the flash when the stamina reaches the most from below, the element's room and the canvas past it.
let clock = 0;
const timers = [];
const made = [];
const canvas = () => {
  const c = { width: 0, height: 0, attrs: {}, getContext: () => ({ clearRect() {}, drawImage() {}, putImageData() {} }),
              getAttribute(n) { return this.attrs[n]; }, setAttribute(n, v) { this.attrs[n] = v; } };
  return c;
};
const el = () => {
  const c = canvas();
  return { className: '', innerHTML: '', title: '', parentNode: null, remove() { this.parentNode = null; }, firstChild: c, lastChild: { innerHTML: '' } };
};
const C = loadScript('stamina.js', { curveAt, toSRGB: (l) => enc(Math.min(1, Math.max(0, l))), UI_FPS: 30, Uint8ClampedArray, devicePixelRatio: 1,
                                     performance: { now: () => clock }, ImageData: function ImageData(d, w, h) { made.push([w, h]); },
                                     setTimeout: (fn, ms) => { timers.push([fn, ms]); return timers.length; }, console,
                                     document: { createElement: (k) => (k === 'canvas' ? canvas() : el()) },
                                     icon: () => null, PARTS: { PaStaminaGauge_00: M, PaExtraStaminaGauge_00: X } });
// (the pictures as above, through the page's own reader of them)
C.gaugeAlphas.clear();
for (const [n, t] of Object.entries(texs)) C.gaugeAlphas.set(n, t);
const box = { offsetParent: {}, getClientRects: () => [1], firstElementChild: null, insertBefore(e) { e.parentNode = this; this.el = e; } };
const st = (now, more = {}) => ({ now, tired: false, extra: 0, fall: 0, extraFall: 0, scale: null, ...more });
C.noteStamina(box, st(2950), 3000);
const cv = box.el.firstChild;
check('the card at rest: the canvas is the rings\' 20 pixels, no margins', cv.attrs.style === 'width:20.00px;height:20.00px;margin:0.00px 0.00px 0.00px 0.00px',
      cv.attrs.style);
clock = 100;
made.length = 0;
C.noteStamina(box, st(3000), 3000);
check('the stamina reaching the most: the flash drawn (the glow\'s 120 texels), a tick asked for', made.length === 1 && made[0][0] === 120
      && timers.length === 1, [made, timers.length]);
const k = 20 / 82, m = (19 * k).toFixed(2);
check('... the canvas past the line by the glow\'s 19 pixels each side (negative margins)',
      cv.attrs.style === `width:${(120 * k).toFixed(2)}px;height:${(120 * k).toFixed(2)}px;margin:-${m}px -${m}px -${m}px -${m}px`, cv.attrs.style);
clock = 100 + 5000 / 30;
made.length = 0;
timers.shift()[0]();
check('... a tick 5 frames on draws it again (no reading needed)', made.length === 1 && made[0][0] === 120 && timers.length === 1, [made, timers.length]);
clock = 100 + 11000 / 30;
made.length = 0;
timers.shift()[0]();
check('... after its 10 frames: the rings alone again, no more ticks', made.length === 1 && made[0][0] === 82 && timers.length === 0, [made, timers.length]);
made.length = 0;
C.noteStamina(box, st(3000), 3000);
check('... the stamina staying full: no second flash', made.length === 0 && timers.length === 0, [made, timers.length]);
clock += 50;
C.noteStamina(box, st(2900), 3200);
clock += 50;
C.noteStamina(box, st(3200), 3200);
check('the most growing as the stamina fills (Born): no flash', timers.length === 0, timers.length);
clock += 2500;
C.noteStamina(box, st(3100), 3200);
clock += 50;
C.noteStamina(box, st(3200), 3200);
check('... once Born\'s 70 frames are over, reaching the most flashes again', timers.length === 1, timers.length);
clock += 1000;
timers.shift()[0]();
// A stamina vessel taken below full: the most read with the stamina (the reading's max) grows at once while the
// once-a-second one (the call's) is still the old: no flash (the game plays Born).
clock += 100;
C.noteStamina(box, st(2500, { max: 3200 }), 3200);
clock += 50;
C.noteStamina(box, st(3400, { max: 3400 }), 3200);
check('a vessel taken below full (the reading\'s own most grown, the other not yet): no flash', timers.length === 0, timers.length);
// Drawn at most 30 times a second: a second reading 10 ms after a drawing waits for the next tick, which draws it.
clock += 100;
made.length = 0;
C.noteStamina(box, st(1700), 3000);
clock += 10;
C.noteStamina(box, st(1690), 3000);
check('a reading 10 ms after a drawing: put off, a tick asked for', made.length === 1 && timers.length === 1, [made.length, timers.length]);
clock += 30;
timers.shift()[0]();
check('... the tick draws the newest reading', made.length === 2 && /1\.7/.test(box.el.lastChild.innerHTML) && timers.length === 0,
      [made.length, box.el.lastChild.innerHTML, timers.length]);
clock += 100;
C.noteStamina(box, st(1800, { extra: 1500 }), 3000);
const w = (158 * k).toFixed(2);
check('1,500 extra: the canvas and its room 158 layout pixels wide (the extra wheels left of the main one)',
      cv.attrs.style === `width:${w}px;height:20.00px;margin:0.00px 0.00px 0.00px 0.00px`, cv.attrs.style);
check('... the title says the extra', /1\.5 extra/.test(box.el.title), box.el.title);
// The Loop's pulse runs while a red stretch shows: the same reading five frames later is drawn again (its colour moved).
made.length = 0;
clock += 100;
const sprint = st(1800, { fall: 300, scale: 0.25 });
C.noteStamina(box, sprint, 3000);
clock += 5000 / 30;
C.noteStamina(box, sprint, 3000);
check('a red stretch pulses: the same reading 5 frames on is drawn again', made.length === 2, made.length);
made.length = 0;
clock += 100;
C.noteStamina(box, st(1800), 3000);
clock += 5000 / 30;
C.noteStamina(box, st(1800), 3000);
check('... at rest nothing pulses: drawn once', made.length === 1, made.length);
done();
