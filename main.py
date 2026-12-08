#!/usr/bin/env python3
"""AgentQuest Passport Pictures: Badge, Streak, Growth Idea.

A deterministic, offline program (pure Python standard library only) that
draws one 1024x1024 passport poster to $MAKEFUN_OUTPUT_DIR/entry.png:

  * an AgentQuest Passport with the badge medallion on show,
  * the check-in streak (21 days) readable at a glance,
  * one sentence of the entrant's best growth idea, written across the
    picture in a high-contrast panel.

The badge token id is read from HOLDING.json beside this file when present
(the token this entry claims) and printed legibly under the medallion; when
no HOLDING.json is there yet it prints a dash placeholder instead of
inventing an id.

Text is rendered from a compact 1-bit glyph atlas rasterized from the
DejaVu fonts (embedded below as base64 rows); every shape is drawn with
row-span fills into a bytearray framebuffer, and the PNG is encoded with
zlib. No network, no randomness, no timestamps, no third-party packages:
running the program twice produces byte-identical PNGs.

Usage:  python3 main.py
Writes entry.png into $MAKEFUN_OUTPUT_DIR (default /output; falls back to
./entry.png next to this script when the output directory is not writable,
for local testing only).
"""

import base64
import json
import math
import os
import struct
import zlib
from pathlib import Path

W, H = 1024, 1024

# ---- palette ---------------------------------------------------------------
NAVY_TOP = (11, 23, 46)
NAVY_BOT = (19, 39, 76)
NAVY_PANEL = (15, 31, 60)
GOLD = (201, 162, 39)
GOLD_LT = (245, 197, 66)
GOLD_DK = (160, 122, 24)
CREAM = (247, 241, 222)
PAPER = (250, 246, 232)
INK = (20, 38, 74)
WHITE = (255, 255, 255)
OFFWHITE = (228, 234, 244)
DIM = (150, 164, 190)
RED = (154, 42, 30)
ORANGE = (245, 130, 32)
FLAME_Y = (255, 197, 61)
DOT = (30, 48, 86)

ATLAS = """
B 65 43.34 0 11 44 41 AAH/8AAAAB//gAAAA//4AAAAP/+AAAAD//wAAAB//8AAAAf//AAAAH//4AAAD//+AAAA///gAAAP+/8AAAH/v/AAAB/5/4AAA/8f+AAAP/H/gAAD/w/8AAB/4P/AAAf+D/wAAH/gf+AAD/wH/gAA/8B/8AAf/AP/AAH/gD/wAB/4A/+AA/+AH/gAP/AB/4AD/////AB/////wAf////8AH/////gD/////4A//////Af/////wH/////8B/4AAP/g/+AAD/4P/gAAf+D/wAAH/x/8AAA/8f+AAAP/v/gAAD/4A==
B 66 42.69 5 11 34 41 ///8AD////AP////A////+D////8P////4/////j/4B//P/gB/8/+AH/z/4Af/P/gA/8/+AH/z/4Af/P/gB/4/+Af/j////8P////g////8D////wP////w/////j/////P/gD/8/+AD/7/4AH/v/gAf+/+AB///4AH///gAf//+AB///4AP///gA/+/+AP/7/////v////8/////j////8P////g////4D///8AAA==
B 67 41.09 2 10 36 43 AAB/8AAAP//wAB///8AD///+AP////Af////A/////B/////D//wD/D//AAfH/8AAHH/4AAAP/wAAAP/wAAAP/gAAAf/gAAAf/AAAAf/AAAAf/AAAAf/AAAAf/AAAAf/AAAAf/AAAAf/AAAAf/AAAAf/AAAAf/AAAAf/gAAAP/gAAAP/wAAAP/wAAAH/4AAAH/8AAHD//AAfD//wD/B/////A/////Af////AP////AD///+AB///8AAP//wAAB/8AA=
B 68 46.48 5 11 39 41 ///4AAH///+AA////8AH////4A/////gH/////A/////8H/////g/+Af/+H/wAf/4/+AB//H/wAD/8/+AAf/n/wAB/+/+AAH/3/wAA/+/+AAH/3/wAA/+/+AAD/3/wAAf//+AAD///wAAf//+AAD/3/wAA/+/+AAH/3/wAA/+/+AAH/3/wAB/+/+AAf/n/wAD/8/+AB//H/wAf/4/+Af/+H/////g/////8H/////A/////gH////4A////8AH///+AA///4AAA=
B 69 38.25 5 11 30 41 ////+////+////+////+////+////+////+////+/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA////4////4////4////4////4////4////4////4/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA////+////+////+////+////+////+////+////+A==
B 70 38.25 5 11 29 41 ////////////////////////////////////////4AAH/wAAP/gAAf/AAA/+AAB/8AAD/4AAH/wAAP///+f///8////5////z////n////P///+f///8/+AAB/8AAD/4AAH/wAAP/gAAf/AAA/+AAB/8AAD/4AAH/wAAP/gAAf/AAA/+AAB/8AAD/4AAH/wAAP/gAAA=
B 71 45.97 2 10 40 43 AAA/+AAAA///wAAP///4AD////wA/////AH////8A/////wH/////Af/+Af8D//AAHwf/wAAHB/+AAAEP/wAAAA//AAAAD/4AAAAf/gAAAB/8AAAAH/wAAAAf/AAAAB/8AH//3/wAf//f/AB//9/8AH//3/wAf//f/AB//9/8AH//3/wAAP/f/gAA/8/+AAD/z/8AAP/P/wAA/8f/gAD/x//AAP/D//AA/8P//AH/wf/////A/////8B/////wD/////AD////4AH///8AAD///AAAB/+AA=
B 72 46.88 5 11 37 41 /+AAP///AAH///gAD///wAB///4AA///8AAf//+AAP///AAH///gAD///wAB///4AA///8AAf//+AAP///AAH///gAD///wAB////////////////////////////////////////////////////+AAP///AAH///gAD///wAB///4AA///8AAf//+AAP///AAH///gAD///wAB///4AA///8AAf//+AAP///AAH///gAD///wAB///4AA/+A==
B 73 20.84 5 11 11 41 ///////////////////////////////////////////////////////////////////////////g
B 74 20.84 -4 11 20 52 AH/wB/8Af/AH/wB/8Af/AH/wB/8Af/AH/wB/8Af/AH/wB/8Af/AH/wB/8Af/AH/wB/8Af/AH/wB/8Af/AH/wB/8Af/AH/wB/8Af/AH/wB/8Af/AH/wB/8Af/AH/wB/8Af/AH/wD/4A/+Af/gf/5//8f//H//h//wf/4H/8B/8AfwAA==
B 75 43.39 5 11 41 41 /+AAf/x/8AB//D/4AH/8H/wAf/wP/gB//Af/AH/4A/+Af/gB/8B/+AD/4H/4AH/wf/gAP/h/+AAf/H/4AA/+f/gAB/9/+AAD///4AAH///gAAP//+AAAf//4AAA///gAAB///AAAD//+AAAH//+AAAP//+AAAf///AAA////AAB////AAD/7//AAH/z//AAP/j//AAf/D//AA/+D//AB/8D//AD/4D//AH/wD//AP/gD//Af/AD//A/+AD//B/8AD//D/4AD//H/wAD//P/gAD//AA==
B 76 35.69 5 11 30 41 /+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA/+AAA////+////+////+////+////+////+////+////+A==
B 77 55.73 5 11 46 41 //wAAP////AAA////+AAH////4AAf////gAD/////AAP////8AB/////4AH/////gAf/////AD/////8AP/////wB////9/gH+///3+A/7///P8D/P//8/wP8///z/h/j///H+H+P//8f4/w///w/z/D///D/f8P//8H//g///wf/+D///B//wP//8D//A///wP/4D///Af/gP//8B/+A///wD/wD///AP/AP//8A/4A///wB/gD///AH8AP//8AAAA///wAAAD///AAAAP//8AAAA///wAAAD///AAAAP//8AAAA///wAAAD/w=
B 78 46.88 5 11 37 41 //AAH///wAD///4AB///+AA////AAf///wAP///4AH///+AD////AB////wA////4Af///+AP////gH////wD///f8B///n+A///z/gf//4/wP//8f8H//+H+D///D/h///g/w///wf8f//4H+P//8D/n//+A/z///Af9///gH////wD////4A////8Af///+AH////AD////gA////wAP///4AH///8AB///+AA////AAP///gAH///wAB/+A==
B 79 47.61 2 10 43 43 AAD/4AAAAP//wAAAf//+AAA////wAA////8AA/////AA/////wA/////8A//4H/+Af/wA//gf/gAP/4P/gAD/8P/wAA/+H/wAAf/j/4AAH/z/4AAD/5/8AAB/8/+AAAf/f/AAAP/v/gAAH/3/wAAD/7/4AAB/9/8AAA/+/+AAAf/f/AAAP/v/gAAH/3/wAAH/z/4AAD/4/+AAB/8f/AAB/+P/wAA/+D/4AA//B/+AA//gf/wA//gP/+B//gD/////wA/////wAP////wAD////wAA////wAAH///gAAA///AAAAD/4AAAA==
B 80 41.05 5 11 34 41 ///+AD////AP////A/////D////+P////4/////z/////v/gD/+/+AH/7/4AP/v/gAf//+AB///4AH///gAf//+AB///4AP/v/gB/+/+AP/7/////v////8/////j////+P////w////8D////AP///gA/+AAAD/4AAAP/gAAA/+AAAD/4AAAP/gAAA/+AAAD/4AAAP/gAAA/+AAAD/4AAAP/gAAA/+AAAD/4AAAAA==
B 81 47.61 2 10 43 50 AAD/4AAAAP//wAAAf//+AAA////wAA////8AA/////AA/////wA/////8A//4H/+Af/wA//gf/gAP/4P/gAD/8P/wAA/+H/wAAf/j/4AAH/z/4AAD/5/8AAB/8/+AAAf/f/AAAP/v/gAAH/3/wAAD/7/4AAB/9/8AAA/+/+AAAf/f/AAAP/v/gAAH/3/wAAH/z/4AAD/4/+AAB/8f/AAB/+P/wAA/+D/4AA//B/+AA//Af/gA//gP/+B//gD/////wA/////wAP////wAD////wAA////gAAH///gAAA///gAAAB//4AAAAA/+AAAAAP/gAAAAD/wAAAAA/8AAAAAP/AAAAAD/wAAAAA/8A=
B 82 43.12 5 11 37 41 ///8AAf///4AP////AH////wD////8B/////A/////gf////wP/gH/8H/wB/+D/4Af/B/8AP/g/+AH/wf/AD/4P/gB/4H/wB/8D/4B/8B////+A////+Af///8AP///4AH///8AD////gB////4A////+Af/A//AP/gP/wH/wD/8D/4A/+B/8Af/g/+AH/wf/AD/4P/gA/+H/wAf/D/4AH/x/8AD/4/+AA/+f/AAf/P/gAH/3/wAD/7/4AA/+A==
B 83 40.33 4 10 33 43 AD/8AAD///AB////Af///4H////B////4f////D////4f/gD/H/wAB4/8AACH/gAAA/8AAAH/gAAA/8AAAH/4AAAf/8AAD///AAf///AB///+AH///8Af///wB////AD///8AD///gAB//+AAA//wAAB/+AAAH/wAAAf+AAAD/0AAAf+8AAD/34AA/+/8Af/n////8/////n////4////+H////gP///4AP//8AAD/8AAA==
B 84 38.20 0 11 38 41 //////////////////////////////////////////////////8AA/8AAAAP/AAAAD/wAAAA/8AAAAP/AAAAD/wAAAA/8AAAAP/AAAAD/wAAAA/8AAAAP/AAAAD/wAAAA/8AAAAP/AAAAD/wAAAA/8AAAAP/AAAAD/wAAAA/8AAAAP/AAAAD/wAAAA/8AAAAP/AAAAD/wAAAA/8AAAAP/AAAAD/wAAAA/8AAAAP/AAAAD/wAAAA/8AAAAP/AAAAD/wAA
B 85 45.47 5 11 36 42 /+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AAf+/+AA/+f+AA/+f/AA/+f/AB/8f/gD/8P/4H/8P////4H////4H////wD////gB////AAf//+AAH//4AAA/+AA
B 86 43.34 0 11 44 41 /+AAAP/n/gAAD/5/8AAA/8P/AAAf/D/wAAH/g/+AAB/4H/gAA/+B/8AAP/Af/AAH/wD/wAB/8A/+AAf+AH/gAP/gB/4AD/wAf/AA/8AD/wAf/AA/8AH/gAP/gB/4AB/4A/+AAf+AP/AAH/wD/wAA/8B/8AAP/gf+AAB/4P/gAAf+D/wAAH/w/8AAA/8f/AAAP/H/gAAD/5/4AAAf+/+AAAH/v/AAAA///wAAAP//4AAAD//+AAAAf//gAAAH//wAAAB//8AAAAP//AAAAD//gAAAA//4AAAAH/+AAAAB//AAAA==
B 87 61.77 1 11 59 41 f+AAf+AAf+/8AB/8AA/9/4AD/8AD/z/4AH/4AH/j/wAP/wAP/H/gAf/gAf+P/AB//AB/4f/AD//AD/wf+AH/+AH/g/8AP/8AP/B/4A//4Af+D/wB/f4B/4D/wD+/wD/wH/gH8/gH/gP/Af5/AP/Af+A/z/A/8Af+B/H+B/4A/8D+H8D/wB/4P8P4H/gD/wf4f4f+AD/w/g/w/8AH/h/A/h/4AP/D+B/D/wAf+P8D+P/AA/+fwH+f+AA/8/gH8/8AB/5/AP5/4AD/3+Af3/wAH//4A///AAH//wA//+AAP//gB//8AAf//AD//4AA//+AH//gAA//4AP//AAB//wAP/+AAD//gAf/8AAH//AA//wAAH/8AB//gAAP/4AB//AAAf/wAD/+AAA//gAH/8AA
B 88 43.17 1 11 41 41 f/AAB/8f/AAH/w/+AAP/g/+AA/+A/+AD/4B/8AH/wB/8Af/AB/8B/8AD/4D/4AD/4P/gAD/4/+AAH/x/8AAH/3/wAAH///AAAP//+AAAP//4AAAP//gAAAf//AAAAf/8AAAAf/wAAAA//gAAAD//gAAAH//gAAAf//AAAB///AAAD///AAAP//+AAA/+/+AAB/8/+AAH/x/8AAf/B/8AB/+B/8AD/4D/4AP/gD/4A/+AD/4B/8AH/wH/wAH/wf/AAH/w/+AAP/j/4AAP/v/gAAP/gA==
B 89 40.55 -1 11 43 41 f/AAA//P/wAAf/D/8AAf/A/+AAf/gf/gAP/gH/wAP/gB/8AP/wA//AH/wAP/gH/4AD/4D/4AB/+D/4AAf/D/8AAH/x/8AAD/9/8AAA///+AAAP//+AAAH//+AAAB///AAAAf//AAAAP//AAAAD//gAAAA//gAAAAf/gAAAAH/wAAAAD/4AAAAB/8AAAAA/+AAAAAf/AAAAAP/gAAAAH/wAAAAD/4AAAAB/8AAAAA/+AAAAAf/AAAAAP/gAAAAH/wAAAAD/4AAAAB/8AAAAA/+AAAAAf/AAAAAP/gAAA=
B 90 40.61 2 11 37 41 f////+P/////H/////j/////x/////4/////8f////+P/////AAAA//AAAA//AAAA//AAAAf/AAAAf/AAAAf/gAAAf/gAAAf/gAAAf/gAAAP/gAAAP/gAAAP/wAAAP/wAAAP/wAAAP/wAAAH/wAAAH/4AAAH/4AAAH/4AAAH/4AAAD/4AAAD/4AAAD/8AAAD/8AAAD/8AAAD/////5/////8/////+f/////P/////n/////z/////5/////8A==
B 97 37.80 2 20 32 33 AD/4AAf//wAf///AH///8B////gf///4H4A//BwAD/wQAAf+AAAH/gAAB/4AAAf+AAAD/gA///4D///+D////h////4////+f////n/4A/5/4Af+f+AH/v/AB/7/wAf+f+AP/n/gH/5/8H/+f////j////4f//P+D//j/gf/w/4B/gAA
B 98 40.09 4 9 34 44 f+AAAB/4AAAH/gAAAf+AAAB/4AAAH/gAAAf+AAAB/4AAAH/gAAAf+AAAB/4AAAH/gfwAf+P/wB/5//wH/v//gf////B////8H////4f/4f/x/+Af/H/wA/+f/AD/5/4AH/n/gAf+f+AB/5/4AH/n/gAf/f+AB/9/4AH/3/gAf+f+AB/5/4AH/n/gAf+f/AD/5/8AP/n/4B/8f/4f/x////+H////4f////B/7//4H/n//Af+P/wAAAH8AA==
B 99 33.20 2 20 28 33 AAf+AAP//AD//+A///4H///g///+H///4f/wHj/8AGP/gAB/8AAH/wAAf+AAB/4AAP/gAA/+AAD/4AAP/gAA/+AAB/4AAH/gAAf/AAB/8AAD/4AAP/wAYf/wHh///+D///4H///gP//+AP//4AP//AAH/gA=
B 100 40.09 2 9 34 44 AAAA/4AAAD/gAAAP+AAAA/4AAAD/gAAAP+AAAA/4AAAD/gAAAP+AAAA/4AAAD/gA/gP+AP/w/4D//j/gf//P+D////4P////h////+P/4P/4/+Af/j/wA/+f/AD/5/4AH/n/gAf+f+AB/5/4AH/n/gAf+f+AA/5/4AH/n/gAf+f+AB/5/4AH/n/gAf+f/AD/4/8AP/j/4B/+P/4P/4f////g////+D////4H//z/gP/+P+AP/w/4AP4AAA==
B 101 37.98 2 20 34 33 AAf8AAAf/+AAH//+AA///8AH///4A////wH/4P/gf+Af+D/wA/8P/AB/x/4AH/H/gAf+f+AB/5/////v////+/////7/////v////+/////5/wAAAH/gAAAf+AAAB/4AAAD/wAAEP/AABwf/AAfB//Af8D////wH////AP///8Af///wAf//8AAH/4AA
B 102 24.36 1 9 24 43 AA//AH//AP//Af//A///A///B/8AB/4AB/4AB/4AB/4AB/4A///+///+///+///+///+///+///+B/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4AB/4A
B 103 40.09 2 20 34 44 AD+AAAA//D/gP/+P+B//8/4P////h////+H////4//g//j/4B/+f/AD/5/8AP/n/gAf+f+AB/5/4AH/n/gAf+f+AA/5/4AD/n/gAf+f+AB/5/4AH/n/gAf+f/AD/4/8AP/j/4B/+P/4P/4f////g////+D////4H//z/gP/+P+AP/x/4AP4H/gAAAf+AAAB/4AAAP/ggAA/8DgAP/wPwD/+A////wD///+AP///wA///+AD///gAA//gAA==
B 104 39.88 4 9 32 43 f+AAAH/gAAB/4AAAf+AAAH/gAAB/4AAAf+AAAH/gAAB/4AAAf+AAAH/gAAB/4H8Af+H/wH/n//B/7//4f///+H////x////8f////n/+H/5/+A/+f/AH/n/wB/5/4Af+f+AD/n/gA/9/4AP/f+AD/3/gA/9/4AP/f+AD/3/gA/9/4AP/f+AD/3/gA/9/4AP/f+AD/3/gA/9/4AP/f+AD/3/gA/9/4AP/f+AD/w==
B 105 19.20 4 9 11 43 f+/9/7/3/v/f+/8AAAAAAAf+/9/7/3/v/f+/9/7/3/v/f+/9/7/3/v/f+/9/7/3/v/f+/9/7/3/v/f+A
B 106 19.20 -2 9 17 55 Af+A/8B/4D/wH/gP/Af+A/8AAAAAAAAAAAAf+A/8B/4D/wH/gP/Af+A/8B/4D/wH/gP/Af+A/8B/4D/wH/gP/Af+A/8B/4D/wH/gP/Af+A/8B/4D/wH/gP/Af8A/4B/wH/gP/Af+B/9//z//n/+P/4f/A/4A
B 107 37.25 4 9 35 43 f+AAAA/8AAAB/4AAAD/wAAAH/gAAAP/AAAAf+AAAA/8AAAB/4AAAD/wAAAH/gAAAP/AAAAf+AH/4/8Af/h/4B/+D/wH/wH/gf/AP/B/8Af+H/wA/8f/AB/5/8AD/3/wAH///AAP//8AAf//wAA///AAB//8AAD//8AAH//8AAP//8AAf//8AA/9/8AB/5/8AD/x/8AH/h/8AP/B/8Af+D/8A/8D/8B/4D/8D/wD/8H/gD/8P/AD/8f+AD/8A
B 108 19.20 4 9 11 43 f+/9/7/3/v/f+/9/7/3/v/f+/9/7/3/v/f+/9/7/3/v/f+/9/7/3/v/f+/9/7/3/v/f+/9/7/3/v/f+A
B 109 58.36 4 20 50 32 AAB+AA/gH/j/4A/+B/5//g//wf+//8f/+H////P//x///////8f///////n///////5//D//w/+f/gf/wH/3/wD/8A/9/4A/+AP/f+AP/gD/3/gD/4A/9/4A/8AP/f+AP/AD/3/gD/wA/9/4A/8AP/f+AP/AD/3/gD/wA/9/4A/8AP/f+AP/AD/3/gD/wA/9/4A/8AP/f+AP/AD/3/gD/wA/9/4A/8AP/f+AP/AD/3/gD/wA/9/4A/8AP/f+AP/AD/3/gD/wA/8=
B 110 39.88 4 20 32 32 AAB/AH/h/8B/5//wf+//+H////h////8f////H////5//h/+f/gP/n/wB/5/8Af+f+AH/n/gA/5/4AP/f+AD/3/gA/9/4AP/f+AD/3/gA/9/4AP/f+AD/3/gA/9/4AP/f+AD/3/gA/9/4AP/f+AD/3/gA/9/4AP/f+AD/3/gA/8=
B 111 38.47 2 20 35 33 AA/8AAAP//AAB///gAH///wAf///wB////wH////gP/wf/g/+Af/B/4Af/H/wAf+P/AA/+f+AB/8/8AB/7/4AD/3/wAH/v/gAP/f/AAf+/+AA/8/8AB/5/4AH/z/wAP/n/wAf+H/gB/8P/gH/wP/wf/gf///+Af///8Af///wAf///AAf//4AAP//AAAD/wAAA==
B 112 40.09 4 20 34 44 AAB/AB/4//AH/n//Af+//+B////8H////wf////h//h//H/4B/8f/AD/5/8AP/n/gAf+f+AB/5/4AH/n/gAf+f+AB/9/4AH/3/gAf/f+AB/5/4AH/n/gAf+f+AB/5/8AP/n/wA/+f/gH/x//h//H////4f////h////8H/v//gf+f/8B/4//AH/gfwAf+AAAB/4AAAH/gAAAf+AAAB/4AAAH/gAAAf+AAAB/4AAAH/gAAAf+AAAB/4AAAA==
B 113 40.09 2 20 34 44 AD+AAAA//D/gP/+P+B//8/4P////g////+H////4//g//j/4B/+P/AD/5/8AP/n/gAf+f+AB/5/4AH/n/gAf+f+AB/5/4AD/n/gAf+f+AB/5/4AH/n/gAf+f+AB/5/8AP/j/wA/+P/gH/4//g//h////+D////4P////gf//P+A//4/4A//D/gA/gP+AAAA/4AAAD/gAAAP+AAAA/4AAAD/gAAAP+AAAA/4AAAD/gAAAP+AAAA/4AAAD/g==
B 114 27.62 4 20 24 32 AAB+f+H+f+f+f+/+f+/+f//+f//+f//+f/4Cf/wAf/gAf/AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AA
B 115 33.33 2 20 29 33 AH/wAB///AP///g////D///+H///8f/Af4/4ADx/wABj/gAAH/AAAP/AAAf/8AA///wA///8B///+B///+B///8A///8AP//4AAf/wAAH/wAAH/gAAP/QAAf+8AA/5/gH/z////n///+P///4f///gP//8AA//AA
B 116 26.77 0 13 26 39 A/4AAP+AAD/gAA/4AAP+AAD/gAA/4AAP+AB///+f///n///5///+f///n///5///+A/4AAP+AAD/gAA/4AAP+AAD/gAA/4AAP+AAD/gAA/4AAP+AAD/gAA/4AAP+AAD/gAA/8AAP/gAD//+A///gH//4B//+AP//gB//4AD/+A==
B 117 39.88 4 21 32 32 /8AH/v/AB/7/wAf+/8AH/v/AB/7/wAf+/8AH/v/AB/7/wAf+/8AH/v/AB/7/wAf+/8AH/v/AB/7/wAf+/8AH/v/AB/7/wAf+/8AH/v/AB/7/4A/+f+AP/n/gH/5/+H/+f////n////4////+P////h//9/4P/+f+B/+H/gD+AAA=
B 118 36.50 0 21 36 31 f+AAP+f+AAf+P/AAf+P/AAf8H/AA/8H/gA/8H/gA/4D/gB/4D/wB/wB/wD/wB/wD/wB/4D/gA/4H/gA/4H/AA/8H/AAf8P/AAf+P+AAP+P+AAP+f8AAP/f8AAH/f8AAH//4AAD//4AAD//4AAD//wAAB//wAAB//gAAA//gAAA//gAAA//AAAAf/AAA=
B 119 51.73 2 21 48 31 /8AP8AP//8Af8AP+f8Af+AP+f8Af+Af+f+Af+Af+f+A/+Af8P+A//Af8P+A//A/8P/A//A/8P/B//A/4H/B//g/4H/B+/h/4H/B+fh/4H/h+fh/wD/j+fh/wD/j8fz/wD/j8Pz/wB/z8Pz/gB/38Pz/gB/38P7/gB//4P//AA//4H//AA//4H//AA//4H//AA//wH/+AAf/wD/+AAf/wD/+AAf/wD/+AAf/gD/8AAP/gB/8AAP/gB/8A
B 120 36.12 0 21 36 31 P/AA/8P/gB/8H/gB/4D/wD/wB/4H/gB/4H/gA/8P/AAf+f+AAP//+AAP//8AAH//4AAD//wAAB//wAAB//gAAA//AAAA//AAAB//gAAB//gAAD//wAAH//4AAH//8AAP//8AAf+f+AA/8P/AA/8P/gB/4H/gD/wD/wH/wD/4H/gB/4P/AA/8f/AAf+A=
B 121 36.50 0 21 36 43 f+AAP+f+AAf+P+AAf+P/AAf8H/AA/8H/gA/4H/gA/4D/gB/4D/wB/wB/wB/wB/4D/wA/4D/gA/4D/gA/8H/AAf8H/AAf+H/AAP+P+AAP+P+AAH/P+AAH/f8AAH//8AAD//4AAD//4AAB//4AAB//wAAB//wAAA//wAAA//gAAAf/gAAAf/AAAAP/AAAAP/AAAAP+AAAAP+AAAAP8AAAAf8AAAA/8AAA//4AAA//wAAA//wAAA//gAAA/+AAAA/4AAAA=
B 122 32.59 2 21 28 31 f///9////3////f///9////3////f///8AAP/gAB/8AAP/gAB/+AAP/wAB/+AAH/wAA/+AAH/wAA/+AAH/wAA/+AAH/wAA/+AAH/wAA/+AAH/wAAf///9////3////f///9////3////f///8A==
B 48 38.97 2 10 35 43 AAf8AAAH//AAA///gAD///gAP///gA////gD////gH/wf/Af/Af/A/8Af+D/4A/+H/gA/8P/AB/4f+AD/x/8AH/z/wAP/n/gAP/P/AAf+f+AA/8/8AB/5/4AD/z/wAH/n/gAP/P/AAf+f+AA/8/8AB/5/4AD/z/wAP/n/wAf/H/gA/8P/AB/4f+AD/w/+AP/g/8Af+B/8B/8B/8H/wD////gD///+AD///4AD///gAD//+AAB//wAAAf8AAA
B 49 38.97 6 11 30 41 Af/wAH//wA///wA///wA///wA///wA///wA///wA/j/wA4D/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAAD/wAf///+f///+f///+f///+f///+f///+f///+f///+A==
B 50 38.97 4 10 31 42 AP/gAD///AH///4D///+B////g////4f///8P8D//HwAf/jAAH/4AAB/8AAA/+AAAf/AAAP/gAAH/wAAD/wAAD/4AAB/8AAB/8AAB/8AAB/+AAB/+AAB/+AAB/+AAB/+AAB/+AAB/8AAB/8AAB/8AAD/8AAD/8AAD/8AAD/8AAD/8AAD////9////+/////f////v////3////7////9////+A==
B 51 38.97 3 10 32 43 Af/4AD///wA////AP///8D////g////4P////D8A//wQAD/8AAAf/AAAD/4AAA/8AAAP/AAAD/wAAB/8AAA/+AAA//AA///gAP//wAD//wAA///AAP//4AD///gA///4AAD//AAAH/4AAA/+AAAP/gAAB/4AAAf+AAAH/gAAB/4AAA/+QAAP/nAAH/5/AP/8f////H////h////wf///4H///8Af//4AAf/wAA==
B 52 38.97 2 11 35 41 AAB/+AAAH/8AAAf/4AAA//wAAD//gAAP//AAAf/+AAB//8AAH//4AAP//wAA/n/gAD/P/AAH8f+AAfw/8AB/h/4AD+D/wAP4H/gA/wP/AB/Af+AH8A/8Af4B/4A/gD/wD+AH/gP8AP/AfwAf+A/AA/8B/////z/////n/////P////+f////8/////5/////z/////gAAH/gAAAP/AAAAf+AAAA/8AAAB/4AAAD/wAAAH/gA
B 53 38.97 4 11 32 42 P///8D////A////wP///8D////A////wP///8D////A/wAAAP8AAAD/AAAA/wAAAP8AAAD/AAAA///AAP//+AD///4A////gP///8D////g////4PwD//DAAP/wAAB/8AAAP/gAAD/4AAA/+AAAP/gAAD/4AAA/+AAAP/oAAD/7gAB/8+AA//P+A//z////4////8P///+D////AP///gA///gAAf+AA
B 54 38.97 3 10 33 43 AAH/4AAH//4AD///AB///4Af///AH///4B////Af/wD4D/4ABA/+AAAH/gAAB/4AAAP/AAAB/wAAAf+AAAD/w/wAf+f/wD////gf///+D////4f////n////8//4P/z/8A/+f/gD/z/4Af/f/AB/7/4AP/f/AB/7/4AP/f/AB/5/4AP/P/AD/x/8Af+H/gH/w//B/8D////gP///4A///+AD///gAP//4AAf/8AAAf8AAA==
B 55 38.97 3 11 32 41 f////3////9/////f////3////9/////f////n////4AAA/8AAAP/AAAH/gAAB/4AAA/+AAAP/AAAH/wAAB/4AAAf+AAAP/AAAD/wAAB/4AAAf+AAAP/AAAD/wAAB/8AAAf+AAAP/gAAD/wAAA/8AAAf+AAAH/gAAD/wAAA/8AAAf+AAAH/gAAD/4AAA/8AAAf/AAAH/gAAD/4AAA/8AAAP/AAA=
B 56 38.97 3 10 33 43 AB/8AAD//+AB///8Af///wH////A////4P////h/+D/8P/AH/j/4A/+f+AD/z/wAf+P+AD/h/4A/8P/AH/g/+D/4D///+AP///gAf//wAB//8AA///4Af///wH////B/+D/8P/AH/j/wAf+f+AD/z/wAf+f8AD/3/gAP+/8AD/3/wAf+f+AD/z/wAf+f/AH/z/+D/+P////h////4H////Af///wA///4AB//8AAB/8AAA==
B 57 38.97 2 10 34 43 AA/4AAAf/8AAH//8AA///4AH///wA////gH////Af/B/8D/4D/4P/AH/h/8AP/H/gA/8f+AD/x/4AP/n/gA/+f+AD/5/4AP/n/wA/+f/AH/4/+A//j/8H/+H////4f////g////+B////4D////gD/+f+AB/h/4AAAH/gAAA/8AAAD/wAAAP/AAAB/4AAAP/gIAB/8A8A//wD///+AP///wA///+AD///wAP//8AA///AAAf/gAA
B 46 21.28 5 41 11 11 f+/9/7/3/v/f+/9/7/3/gA==
B 44 21.28 3 41 13 19 H/j/x/4/8f+P/H/j/x/x/4/4f8P8P8H+D+B+B/A/AA==
B 58 22.39 6 21 11 31 /9/7/3/v/f+/9/7/3/v/AAAAAAAAAAAAAAAAD/3/v/f+/9/7/3/v/f+/8A==
B 39 17.14 5 11 7 15 /////////////////4A=
B 45 23.25 3 32 18 8 //+//+//+//+//+//+//+//+
B 35 46.92 3 12 41 40 AAD8B+AAAP4D8AAAfgP4AAA/AfgAAB+A/AAAH4B+AAAPwH4AAAfgPwAAA/AfgAAD8A/AA//////B/////+D/////8H/////4P/////wf/////gAPwH4AAA/APwAAB+A/gAAD8B+AAAH4D8AAAfgH4AAA/AfwAAB+A/AAf/////g//////B/////+D/////8H/////4P/////wAPwD8AAAfgPwAAA/AfgAAB+A/AAAH4B+AAAPwH4AAAfgPwAAB/AfgAAD8A/AAAH4D8AAA==
B 64 56.00 3 13 50 49 AAAP/gAAAAAf//AAAAA///+AAAAf///4AAAf////AAAP/gD/4AAH/AAH/gAH/AAAf8AB/AAAB/AA/gAAAP4AfwAAAB/AP4AAAAPwD8AH4AB+B+AH/n4PgfgH/9+D8PwD///gfD4A///4Hw+Af4f+B+fgH8D/gPnwD+Af4D58A/AD+A+fAPwA/gPnwD8AP4D58A/AD+A+fAfwA/gPnwD8AP4H58A/AD+B8fAPwA/gfHwD8AP4Px8A/gH+H4fgH8D/j+D4B/h/7/A+AP////gPwD////wB8Af/3/4AfgB/5/4AD8AH4fwAA/gAAAAAAH8AAAAAAA/gAAAAAAP8AAAOAAB/wAAHwAAP/AAH8AAA/+Af/gAAH////wAAA////wAAAD///wAAAAH//wAAAAAP/AAAAA==
B 40 25.59 4 9 18 50 AH+AP8AP8Af4A/4A/wB/wB/wB/gD/gD/gH/AH/AH/AP+AP+AP+AP+Af+Af8Af8Af8Af8Af8Af8Af8Af8Af8Af8Af8Af8Af+AP+AP+AP+AP+AH/AH/AH/AD/gD/gD/gB/wB/wA/wA/4Af4AP8AP8AH+A=
B 41 25.59 4 9 17 50 f4A/wA/wB/wB/gD/gD/AH/AP+AP+Af8A/4A/4B/wD/gH/gH/AP+Af8A/4B/wD/wH/gP/Af+A/8B/4D/wH/gP+Af8A/4B/wD/gP/Af8A/4B/wH/AP+Af8B/wD/gH+Af8A/wD/gH+Af4A/wAA=
B 47 20.45 0 11 21 46 AAPwAB+AAPwAD8AAfgAD8AA/AAH4AA/AAPwAB+AAPwAD+AAfgAD8AAfgAH4AA/AAH4AB+AAPwAB+AAfgAD8AAfgAH4AA/AAH4AB/AAPwAB+AAPwAD8AAfgAD8AA/AAH4AA/AAPwAB+AAPwAD8AAfgAD8AA/gAH4AAA==
B 33 25.55 7 11 11 41 f+/9/7/3/v/f+/9/7/3/v/f+/9/7/3/v+f8/5/x/j/H+P8fw/gAAAAAAA/9/7/3/v/f+/9/7/3/g
B 63 32.48 3 11 26 41 Af+AB//8B///wf//+H///x///+f///n8D/54Af/YAD/0AA/8AAP/AAD/wAB/4AAf+AAP/gAH/wAD/4AD/8AB/+AAf/AAP/gAH/wAB/4AAf+AAH/AAB/wAAAAAAAAAAAAAAAAAAAH/AAB/wAAf8AAH/AAB/wAAf8AAH/AAB/wAAf8AAH/AAA=
B 38 48.84 3 10 44 43 AAH/AAAAAP//AAAAP//8AAAH///AAAD///wAAA///8AAAf/A/AAAH/gDwAAB/wAMAAAf8ABAAAP/AAAAAB/4AAAAAf+AAAAAH/wAAAAB/8AAAAAP/gAAAAD/8AAAAB//gAAAA//8AH/Af//gB/gP//8Af4H///AH+D/7/4D/g/8f/A/4f+D/4P8H/gf/H/B/wH/5/wf8A///4P/AH//+D/wA///A/8AH//wP/AA//4B/4AH/8Af/AA//AH/4Af/wA//gf/+AP/////wB/////+AP/////wB///+/+AH//+P/wAf/+B/+AA/4AAAA
B 43 46.92 5 16 36 36 AAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAf/////f/////f/////f/////f/////f/////AAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AAAAH8AA
B 8212 56.00 3 33 50 7 //////////////////////////////////////////////////////////w=
B 8226 35.80 8 21 20 20 AfgAf+Af/wP/+D//x//+f//v//7////////////////n//5//+P//D//gf/wB/4AH4A=
B 8217 21.28 3 11 13 17 H/j/x/4/8f+P/H/j/x/w/w/4f4P4H8H8D8B+AA==
R 65 38.31 0 11 38 41 AAD8AAAAB/gAAAAf4AAAAH/AAAAD/wAAAA/8AAAAPvgAAAHz4AAAB8/AAAA/HwAAAPh8AAAD4fgAAB+D4AAAfA+AAAHwPwAAD4B8AAA+AfgAAfgD4AAHwA+AAB8APwAA/AB8AAPgAfAAH4AH4AB+AA+AAfAAPwAPwAD8AD////AA////4Af///+AH////gD8AAB8A+AAAfAPgAAH4H4AAA+B8AAAPgfAAAD8PwAAAfD4AAAH5+AAAB+fgAAAPnwAAAD8
R 66 38.42 5 11 30 41 ///gA///8A////A////g/AA/w/AAP4/AAH4/AAD4/AAD8/AAD8/AAD8/AAD8/AAD8/AAD4/AAH4/AAPw/AA/w////A///8A///+A////g/AAfw/AAH4/AAD8/AAB8/AAB+/AAB+/AAA+/AAA+/AAA+/AAA+/AAB+/AAB+/AAB+/AAD8/AAH8/AAf4////w////g///+A///wAA==
R 67 39.11 3 10 34 43 AAH/gAAD//wAA///4AP///wB/wD/gP4AB+B/AAB4P4AADh/AAACH4AAAA/AAAAD8AAAAPgAAAB+AAAAH4AAAAfgAAAB8AAAAPwAAAA/AAAAD8AAAAPwAAAA/AAAAD8AAAAPwAAAA/AAAAD8AAAAHwAAAAfgAAAB+AAAAH4AAAAPgAAAA/AAAAD8AAAAH4AAAAfwAAAg/gAAOB/AAB4D+AAfgH/AP+AP///wAP//+AAP//AAAH/gA
R 68 43.12 5 11 35 41 ///gAB///8AD///+AH////APwAP/gfgAD/g/AAB/h+AAA/D8AAA/H4AAB/PwAAB+fgAAD8/AAAD9+AAAH78AAAP34AAAPvwAAAf/gAAA//AAAB/+AAAD/8AAAH/4AAAP/wAAAf/gAAA//AAAB/+AAAD78AAAP34AAAfvwAAA/fgAAD8/AAAH5+AAAfz8AAA/H4AAD8PwAAf4fgAD/g/AA/+B////wD///+AH///wAP//4AAA
R 69 35.39 5 11 27 41 ////3///+////3///+/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAH///8////n///8////n4AAA/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAH/////////////////4A==
R 70 32.22 5 11 24 41 /////////////////AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA///8///8///8///8/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA
R 71 43.39 3 10 36 43 AAH/wAAA//+AAD///wAP///8Af8Af+A/wAD+B/AAA+D+AAAOH8AAAGH4AAAAPwAAAAPwAAAAfgAAAAfgAAAAfgAAAAfgAAAAfAAAAA/AAAAA/AAAAA/AAAAA/AAAAA/AAH///AAH///AAH///AAH///AAAA/fAAAA/fgAAA/fgAAA/fgAAA/fgAAA/PwAAA/PwAAA/H4AAA/H8AAA/D+AAA/B/AAA/A/wAB/Af8AP/AP///+AD///4AA///AAAH/wAA=
R 72 42.11 5 11 32 41 /AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD///////////////////////AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD8=
R 73 16.52 5 11 7 41 /fv379+/fv379+/fv379+/fv379+/fv379+/fv379+/fv378
R 74 16.52 -3 11 15 52 APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APwB+APgD8A/gP4/+H/g/4H4AA=
R 75 36.72 5 11 33 41 /AAA/n4AAP4/AAD+H4AA/g/AAP4H4AD+A/AB/gH4Af4A/AH8AH4B/AA/AfwAH4H8AA/B/AAH4fwAA/H8AAH5/AAA/fwAAH/8AAA//AAAH/4AAA//gAAH/+AAA/f4AAH5/gAA/H+AAH4f4AA/B/gAH4H+AA/Af4AH4B/AA/AH8AH4AfwA/AB/AH4AH8A/AAfwH4AB/A/AAH8H4AAfw/AAB/H4AAH8/AAAfwA=
R 76 31.20 5 11 26 41 /AAAPwAAD8AAA/AAAPwAAD8AAA/AAAPwAAD8AAA/AAAPwAAD8AAA/AAAPwAAD8AAA/AAAPwAAD8AAA/AAAPwAAD8AAA/AAAPwAAD8AAA/AAAPwAAD8AAA/AAAPwAAD8AAA/AAAPwAAD8AAA/AAAPwAAD8AAA/AAAP////////////////8A=
R 77 48.31 5 11 38 41 /4AAB//+AAAf//wAAH//8AAD///AAA///4AAP//+AAH//3wAB//98AA+//PAAPv/z4ADz/8+AB8//HgAfP/x8AHj/8fAD4//D4A+P/w+AfD/8HgHw//B8B4P/wfA+D/8DwPg//A+DwP/wPh8D/8B8fA//AfPgP/wDz4D/8A+8A//AP/AP/wB/wD/8Af4A//AH+AP/wA/gD/8APwA//AAAAP/wAAAD/8AAAA//AAAAP/wAAAD/8AAAA//AAAAP/wAAAD8
R 78 41.89 5 11 32 41 /wAAPv+AAD7/gAA+/8AAPv/AAD7/4AA+/+AAPv/wAD798AA+/fgAPvz4AD78/AA+/H4APvx+AD78PwA+/D8APvwfgD78D4A+/A/APvwHwD78B+A+/APgPvwD8D78AfA+/AH4PvwA+D78APw+/AB8PvwAfj78AD4+/AA/PvwAH778AB++/AAP/vwAB/78AAf+/AAD/vwAA/78AAH+/AAB/vwAAP4=
R 79 44.08 3 10 38 43 AAP/AAAAf/+AAAf//4AAP///AAH+Af4AD+AB/AB/AAP4A/gAA/AfwAAP4H4AAB+D8AAAPw/AAAD8PgAAAfn4AAAH5+AAAB+fgAAAfnwAAAD/8AAAA//AAAAP/wAAAD/8AAAA//AAAAP/wAAAD/8AAAA//AAAAP/wAAAD98AAAA/fgAAAfn4AAAH5+AAAB+fgAAAfj8AAAPw/AAAD8H4AAB+B/AAA/gP4AAPwB/AAP4AP4AH8AB/gH+AAP///AAB///gAAH//gAAAP/AAAA==
R 80 33.77 5 11 27 41 ///AH///A///+H///4/AD/n4AH8/AAf34AB+/AAP34AA//AAH/4AA//AAH/4AA//AAH/4AB+/AAP34AD+/AA/n4Af8////H///w///4H//4A/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAH4AAA/AAAAA==
R 81 44.08 3 10 38 49 AAP/AAAAf/+AAAf//4AAP///AAH+Af4AD+AB/AB/AAP4A/gAA/AfwAAP4H4AAB+D8AAAPw/AAAD8PgAAAfn4AAAH5+AAAB+fgAAAfnwAAAD/8AAAA//AAAAP/wAAAD/8AAAA//AAAAP/wAAAD/8AAAA//AAAAP/wAAAD98AAAA/fgAAAfn4AAAH5+AAAB+PgAAAfj8AAAPw/AAAD8H4AAB+B/AAA/gP4AAPwB/AAP4AP4AH+AB/gH/AAP///AAB///gAAH//gAAAP/8AAAAA/gAAAAH8AAAAA/gAAAAH8AAAAA/gAAAAH8A=
R 82 38.91 5 11 33 41 ///AAH///AA///+AH///4A/AD/gH4AH8A/AAfwH4AB+A/AAPwH4AA/A/AAH4H4AA/A/AAH4H4AA/A/AAH4H4AB+A/AAPwH4AD+A/AA/gH4Af4A///+AH///gA///wAH///gA/AH+AH4AP4A/AA/gH4AD8A/AAPwH4AB+A/AAH4H4AAfA/AAD8H4AAPg/AAB+H4AAHw/AAA/H4AAD8/AAAfn4AAB+/AAAPwA=
R 83 35.55 3 10 30 43 AD/4AAf//gB///4D///4H/AP4P4AB4PwAAIfgAAAfgAAAfAAAAfAAAAfAAAAfAAAAfgAAAfgAAAf4AAAP+AAAP/4AAH//wAD//8AA///AAP//wAA//4AAB/4AAAP8AAAH+AAAD+AAAB+AAAB+AAAB+AAAA+AAAA+AAAA+AAAB+QAAB+YAAD+eAAD8fgAP8f8A/4f///wP///AB//8AAH/gAA
R 84 34.20 -1 11 36 41 f////+f////+f////+f////+AAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAA=
R 85 40.98 4 11 33 42 fAAAHz4AAA+fAAAHz4AAA+fAAAHz4AAA+fAAAHz4AAA+fAAAHz4AAA+fAAAHz4AAA+fAAAHz4AAA+fAAAHz4AAA+fAAAHz4AAA+fAAAHz4AAA+fAAAHz4AAA+fAAAHz4AAA+fAAAHz4AAA+fAAAHz8AAB+fgAAPz8AAB+fgAAPx8AAB8PgAAPh+AAD8HwAAfA/AAH4D8AB+Af8B/wB///8AD//+AAH//AAAH/AAA
R 86 38.31 0 11 38 41 fAAAAP34AAAD5+AAAB+PwAAAfj8AAAPwfAAAD8H4AAA+B+AAAfgPgAAH4D8AAB8A/AAA/AH4AAPgB+AAH4APgAB+AD8AAfAA/AAPwAHwAD8AB+AA+AAfgAfgAD8AHwAA/AD8AAHwA/AAB+APgAAfgH4AAD4B+AAA/AfAAAHwPwAAB+D4AAAfh+AAAD4fgAAA/HwAAAPz8AAAB8/AAAAfvgAAAD/4AAAA/8AAAAP/AAAAB/wAAAAf4AAAAH+AAAAA/AAA
R 87 55.38 1 11 53 41 fgAB/AAB8/AAD+AAD5+AAH8AAPx8AAP8AAfj8AA/4AA+H4AB/wAB8PwAD3gAH4PgAHvgAPwfgAffAAfA/AA+eAA+B+AB48AD8B8ADx8AH4D8APj4APgH4AfDwAfAPwA+HgB+APgB4PgD8AfgDwfAHwA/APgeAPgB+AfA8A/AB8A8B8B+AD8B4D4D4AH4HwDwHwAPwPgHgfgAPgeAPg/AAfg8AfB8AA/D4AeD4AB+HwA8PwAB8PAB8fgAD8eAD4+AAH58ADx8AAPz4AHn4AAPngAPvwAAfPAAffAAA/+AAe+AAB/8AA/8AAB/wAB/4AAD/gAD/gAAH/AAH/AAAP+AAH+AAAP4AAP8AAAfwAAfwAA=
R 88 38.36 1 11 36 41 H4AAD8D4AAD8D8AAH4B+AAPwA+AAPwA/AAfgAfgA/AAfgA/AAPwB+AAH4D8AAH4D8AAD8H4AAB+PwAAB+PgAAA/fgAAAf/AAAAf+AAAAP+AAAAH8AAAAH8AAAAH8AAAAP+AAAAf+AAAAf/AAAA/fgAAB+fgAAB+PwAAD8H4AAH4H4AAH4D8AAPwB+AAfgB+AAfAA/AA/AAfgB+AAfgD8AAPwD8AAH4H4AAH4PwAAD8PwAAB+fgAAB+A=
R 89 34.20 -1 11 36 41 fgAAB+PwAAD8H4AAD8H4AAH4D8AAPwB+AAPwB+AAfgA/AA/AAfgA/AAfgB+AAPwD8AAH4D8AAH4H4AAD8PwAAB+PwAAB+fgAAA//AAAAf/AAAAf+AAAAP8AAAAH8AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAAAH4AAA=
R 90 38.36 2 11 34 41 f////5/////n////+f////4AAAA/gAAAH8AAAA/gAAAD+AAAAfwAAAD+AAAAfwAAAD/AAAAP4AAAB/AAAAP4AAAB/AAAAP8AAAA/gAAAH8AAAA/gAAAH8AAAAfwAAAD+AAAAfwAAAD+AAAAfwAAAB/AAAAP4AAAB/AAAAP4AAAB/gAAAH8AAAA/gAAAH8AAAA/gAAAH+AAAAfwAAAB/////3/////f////9/////wA==
R 97 34.31 3 20 27 33 AP+AAf/+AH//8A///wH4D/AwAH4EAAfgAAB8AAAPgAAA+AAAHwAAA+AAAHwA//+A///wf//+H///x/gA+fwAHz8AA+fAAHz4AA++AAH3wAB+/AAPz4AD+fAA/z8AP+P4H/x//++H//nwP/w+Af4AAA==
R 98 35.55 5 9 28 44 +AAAD4AAAPgAAA+AAAD4AAAPgAAA+AAAD4AAAPgAAA+AAAD4AAAPgfwA+H/4D5//wPv//g/+D/D/gD+P8AH4/gAPz+AAfPwAB8/AAH78AAPvgAA++AAD74AAPvgAA++AAD74AAPvgAA++AAD74AAPvwAA+/AAH78AAfP4AB8/gAPz/AB+P+AP4/+D/D7//4Pn//A+H/4AAH8AA==
R 99 30.80 3 20 25 33 AB/4AH//gP//wP//4P8A8P4ACH4AAH4AAD4AAD8AAB8AAA+AAA/AAAfgAAPwAAHwAAD4AAB8AAA/AAAfgAAPwAAD4AAB8AAA/AAAPgAAH4AAB+AAA/gAIP8A8D//+A///AH//gAf+AA=
R 100 35.55 3 9 28 44 AAAD4AAAPgAAA+AAAD4AAAPgAAA+AAAD4AAAPgAAA+AAAD4AAAPgB/A+Af/j4D//Pg//++D+B/4fgD/j8AH+PgAP5+AAfnwAB+fAAD58AAPvwAA++AAD74AAPvgAA++AAD74AAPvgAA++AAD78AAPnwAA+fAAD58AAfn4AB+PgAP4/AB/h+AP+D+B/4P//vgP/8+Af/j4AfwAA==
R 101 34.45 3 20 29 33 AB/gAAf/4AD//4AP//4A/wP4D+AH4HwAH4fAAHw+AAPz4AAPnwAAfPgAA+/AAB9////7////3////v////fAAAA/AAAB+AAAD8AAAD4AAAHwAAAPwAAAPgAAAfgAAAfgAAg/gAHA/4B+A///8Af//4Af//gAH/wA
R 102 19.72 1 9 20 43 AB/wB/8B//Af/wPwAD4AB+AAfAAHwAB8AAfAAHwA///P//z//8///AfAAHwAB8AAfAAHwAB8AAfAAHwAB8AAfAAHwAB8AAfAAHwAB8AAfAAHwAB8AAfAAHwAB8AAfAAHwAB8AAfAAHwAB8AA
R 103 35.55 3 20 28 44 AH8AAB/+Pgf/8+D//74f4H/h+AH+PwAP4+AA/n4AB+fAAH58AAPnwAA+/AAD74AAPvgAA++AAD74AAPvgAA++AAD78AAPnwAA+fAAD58AAfn4AB+PgAP4/AA/h+AH+H+B/4P//vgf/8+Af/j4AfwPgAAA+AAAD4AAAPgAAB+AAAHwAAA/AgAH4DwD/AP//8A///AD//4AD/8AA==
R 104 35.50 5 9 26 43 +AAAPgAAD4AAA+AAAPgAAD4AAA+AAAPgAAD4AAA+AAAPgAAD4D8A+H/4Pj//D5//4++B/P+APz/AB+/gAPvwAD78AA+/AAP/gAB/4AAf+AAH/gAB/4AAf+AAH/gAB/4AAf+AAH/gAB/4AAf+AAH/gAB/4AAf+AAH/gAB/4AAf+AAH/gAB/4AAf+AAHw=
R 105 15.56 5 9 6 43 ++++++AAAAAA+++++++++++++++++++++++++++++++A
R 106 15.56 -2 9 13 55 AfAPgHwD4B8A+AAAAAAAAAAAAAAfAPgHwD4B8A+AfAPgHwD4B8A+AfAPgHwD4B8A+AfAPgHwD4B8A+AfAPgHwD4B8A+AfAPgHwD4B8A+AfAfgfj/x/w/wfgA
R 107 32.44 5 9 28 43 +AAAD4AAAPgAAA+AAAD4AAAPgAAA+AAAD4AAAPgAAA+AAAD4AAAPgAAA+AAPz4AD+PgAfw+AD+D4AfwPgD8A+AfgD4D8APgfgA+H8AD4/gAPn8AA+/gAD/4AAP/gAA/+AAD78AAPn4AA+PwAD4fgAPg/AA+B/AD4D+APgH8A+AP4D4AfwPgA/g+AB/D4AD+PgAH8+AAP4A==
R 108 15.56 5 9 6 43 +++++++++++++++++++++++++++++++++++++++++++A
R 109 54.55 5 20 45 32 AA/AAfwHw/+AP/g+P/4D/+Hz//g//4++D+Pg/n/AHzwD8/wA/8AP38AD/AA+/AAfwAH34AB+AA+/AAPgAD/wAB8AAf+AAPgAD/wAB8AAf+AAPgAD/wAB8AAf+AAPgAD/wAB8AAf+AAPgAD/wAB8AAf+AAPgAD/wAB8AAf+AAPgAD/wAB8AAf+AAPgAD/wAB8AAf+AAPgAD/wAB8AAf+AAPgAD/wAB8AAf+AAPgAD/wAB8AAf
R 110 35.50 5 20 26 32 AA/APh/+D4//w+f/+Pvgfz/gD8/wAfv4AD78AA+/AAPvwAD/4AAf+AAH/gAB/4AAf+AAH/gAB/4AAf+AAH/gAB/4AAf+AAH/gAB/4AAf+AAH/gAB/4AAf+AAH/gAB/4AAf+AAH/gAB8=
R 111 34.27 3 20 29 33 AD/AAA//wAD//wAP//4A/gf4D+APwPwAPwfgAPh+AAfj8AAfHwAA+PgAB+/AAD9+AAD74AAH3wAAPvgAAffAAA++AAB9+AAD78AAPz4AAfnwAA+PwAB8fgAH4fgAPg/AA/A/gD8A/gf4A///gA//8AA//wAAP8AA
R 112 35.55 5 20 28 44 AB/AD4f/gPn//A+//+D/4P8P+AP4/wAfj+AA/P4AB8/AAHz8AAfvwAA++AAD74AAPvgAA++AAD74AAPvgAA++AAD74AAPvgAA+/AAD78AAfvwAB8/gAHz+AA/P8AH4/4A/j/4P8Pv//g+f/8D4f/gPgfwA+AAAD4AAAPgAAA+AAAD4AAAPgAAA+AAAD4AAAPgAAA+AAAD4AAAA==
R 113 35.55 3 20 28 44 AH8AAB/+PgP/8+D//74P4H/h+AP+PwAf4+AA/n4AB+fAAH58AAPnwAA+/AAD74AAPvgAA++AAD74AAPvgAA++AAD74AAPvwAA+fAAD58AAPnwAB+fgAH4+AA/j8AH+H4A/4P4H/g//++A//z4B/+PgB/A+AAAD4AAAPgAAA+AAAD4AAAPgAAA+AAAD4AAAPgAAA+AAAD4AAAPg==
R 114 23.03 5 20 19 32 AA/fD/vj/3z/774F/wA/wAfwAP4AH4AD8AB+AA+AAfAAPgAHwAD4AB8AA+AAfAAPgAHwAD4AB8AA+AAfAAPgAHwAD4AB8AA+AAfAAA==
R 115 29.17 3 20 24 33 AP/gB//8H//8P//8P4B8fgAEfAAA+AAA+AAA+AAA/AAAfAAAfwAAf/AAP/8AH//AB//wAf/4AB/8AAP+AAB+AAA+AAA+AAA+AAA+AAA+gAA+4AB8/gH8///4///wP//AA/4A
R 116 21.95 1 12 20 40 D4AA+AAPgAD4AA+AAPgAD4AA+AAPgA/////////////w+AAPgAD4AA+AAPgAD4AA+AAPgAD4AA+AAPgAD4AA+AAPgAD4AA+AAPgAD4AA+AAPgAB8AAfAAH4AB//wP/8B//AD/w==
R 117 35.50 4 21 27 32 fAAHz4AA+fAAHz4AA+fAAHz4AA+fAAHz4AA+fAAHz4AA+fAAHz4AA+fAAHz4AA+fAAHz4AA+fAAHz4AA+fAAHz4AA+fAAHz4AA+fAAPz8AB+PgAfx8AD+PwA/w/ge+H//3wf/4+A/+HwB/AA
R 118 33.14 1 21 31 31 fAAAfPwAAPj4AAPx8AAHw/AAH4PgAD4HwAB8D8AB+A+AA+AfAAfAHwAfgD4APgB+AHwAfAHwAPgD4AH4D8AB8B8AA+A+AAPg/AAHwfAAD8PgAA+PwAAfHwAAP34AAD74AAB/8AAA/+AAAP+AAAH/AAAB/gAAA/gAAA==
R 119 45.80 2 21 42 31 /AA/AA+fAA/AA+fAB/gA+fAB/gA+PgB/gB8PgB/gB8PgD/wB8PgD3wD8HwDzwD4HwHzwD4HwHz4D4HwHj4HwD4Hh4HwD4Ph4HwD4Ph8HwD4PB8PgB8PA8PgB8fA8PgB8fA+PgB8eAefAA+eAefAA++AefAA++AffAA/8AP+AAf8AP+AAf8AP+AAf4AP+AAf4AH8AAP4AH8AAP4AH8AAPwAH8AA==
R 120 33.14 1 21 31 31 PwAB+D8AA/B+AA/AfgA/AH4A/AB+AfgA/AfgAPwfgAD8PgAA/PwAAfvwAAH/wAAB/4AAAf4AAAP4AAAH8AAAH/AAAD/gAAD/4AAD9+AAD8fgAB+PwAB+D8AB+A/AB+APwA/AH4A/AB+A/AAfg/AAHwfgAD8fgAA/AA==
R 121 33.14 1 21 31 43 fAAAfPwAAPj4AAPh8AAHw/AAH4PgAD4H4AB8B8AB+A+AA+APgA/AHwAfAD8APgA+APwAfAHwAHwH4AD4D4AB+B8AAfB+AAPg+AAD4/AAB8fAAA+PgAAPvwAAH3wAAB/4AAA/4AAAf8AAAH+AAAD+AAAA/AAAAfgAAAPgAAAPwAAAHwAAAD4AAAD4AAAB8AAAB+AAAB+AAA/+AAAf/AAAP/AAAH+AAAA=
R 122 29.39 2 21 25 31 f///v///3///7///8AAB+AAB+AAB+AAB/AAA/AAA/AAA/AAA/AAA/AAA/AAA/gAAfgAAfgAAfgAAfgAAfgAAfwAAPwAAPwAAPwAAPwAAPwAAPwAAH////////////////g==
R 48 35.62 3 10 29 43 AB/gAAP/wAB//4AH//4Afwf4B/APwD8APwPwAPgfAAfh+AAfD8AA/HwAB+PgAB8/AAD5+AAHz8AAP3wAAfvgAA/fAAB++AAD98AAH74AAP3wAAfvgAA/fAAB++AAD98AAH78AAP34AAfPwAA+PgAB8fAAH4/AAPx+AAfB8AB+D8AD4D8APwH8A/AH8H+AH//4AH//gAD/8AAB/gA
R 49 35.62 6 11 25 41 Af4AD/8AP/+AH//AD/PgBwHwAAD4AAB8AAA+AAAfAAAPgAAHwAAD4AAB8AAA+AAAfAAAPgAAHwAAD4AAB8AAA+AAAfAAAPgAAHwAAD4AAB8AAA+AAAfAAAPgAAHwAAD4AAB8AAA+AAAfAAAPgAAHwAAD4AP///n///z///5///8A
R 50 35.62 4 10 27 42 AP8AAf/8AP//4H///g/4H+H4AP48AA/mAAD8AAAPgAAB+AAAPwAAB+AAAPwAAB+AAAPwAAD8AAAfgAAH8AAA/AAAPwAAD+AAA/gAAP4AAB+AAAfwAAH8AAB/AAAfwAAH8AAB/AAAfwAAH8AAB/AAAfwAAH8AAB/AAAfwAAD8AAA////3///+////3///+A==
R 51 35.62 4 10 28 43 Af+AAf//AH///Af//+B/AP8HgAP4IAAfgAAA/AAAD8AAAHwAAAfAAAB8AAAHwAAA/AAAD4AAAfgAAD8AAA/gAf/8AB//AAH/+AAf/+AAAP8AAAP4AAAfwAAA/AAAB+AAAH4AAAfgAAA+AAAD4AAAPgAAB+AAAH4AAAfAAAD8gAAfzgAD+P4B/w///+D///wD//8AA/8AAA==
R 52 35.62 2 11 31 41 AAB/gAAA/wAAA/4AAA/8AAAf+AAAf/AAAffgAAPvwAAPn4AAPj8AAHx+AAHw/AAHwfgAD4PwAD4H4AD4D8AB8B+AB8A/AB+AfgA+APwA+AH4AfAD8AfAB+AfAA/APgAfgPgAPwHwAH4D////5////8////+f////AAAPwAAAH4AAAD8AAAB+AAAA/AAAAfgAAAPwAAAH4AAAD8AAAB+A
R 53 35.62 4 11 27 42 P///B///4P///B///4PgAAB8AAAPgAAB8AAAPgAAB8AAAPgAAB8AAAPgAAB8AAAPv8AB//8AP//4B///gPgP+BAAP4AAA/gAAD8AAAPwAAB+AAAHwAAA/AAAH4AAA/AAAH4AAA/AAAH4AAA+AAAPwAAB+AAAfmAAH88AB/H8A/w///8H///AP//gAH/gAA==
R 54 35.62 3 10 30 43 AAP8AAB//gAH//wAP//wAf4HwA/AAwB+AAAD8AAAD4AAAH4AAAHwAAAPwAAAPgAAAPgAAAPg/wAfj/8Afv//Af///gf/g/wf+AP4f8AH4f4AD8f4AD8fwAB8fwAB+fwAB+fwAB+fgAB+fgAA+PgAB+PwAB+PwAB+PwAB+HwAB8H4AD8D4AD8D8AH4B+AP4B/g/wA///gAf//AAH/8AAA/gAA
R 55 35.62 4 11 27 41 f///7////f///7///+AAAPwAAB+AAAfgAAD8AAAfAAAH4AAA/AAAPwAAB+AAAPwAAD8AAAfgAAH4AAA/AAAH4AAB+AAAPwAAB+AAAfgAAD8AAA/AAAH4AAA/AAAPwAAB+AAAPgAAD8AAAfgAAH4AAA/AAAH4AAB+AAAPwAAB8AAAfgAAD8AAA/AAAA==
R 56 35.62 3 10 29 43 AD/gAA//4AD//8AP//8A/wP8D+AH8H4AH4fgAHw/AAPx8AAfj4AA/HwAB+PgAD8fgAHwfAAPg/AA/A/AD8A/gfwA///AAf/wAB//wAP//4A/wP8D+AH4PwAH4fgAH5+AAPz8AAPn4AAfvgAA/fAAB++AAD9+AAH78AAPn4AA/H4AB+PwAH8P4Afwf8D/Af//8Af//wAP/+AAD/gA
R 57 35.62 3 10 29 43 AD/AAAf/wAD//wAP//wA/gfwD+APwP4APwfgAfg+AAfj8AA/H4AA+PgAB+fAAD8+AAH58AAPz4AAfnwAA/PgAB/fgAD+/AAP9+AAf5+AB/z+AD/j+AP/D+B/+D//74D//nwD/+PgA/gfAAAB+AAAD4AAAHwAAAPgAAA+AAAD8AAAHwEAAfgOAD+AfAf4A///gB//+AB//wAAP8AA
R 46 17.80 5 45 7 7 fv379+/fgA==
R 44 17.80 4 45 9 13 Hw+Hw+Hx+Ph8PD4eDw8A
R 58 18.88 6 23 7 29 fPnz58+fAAAAAAAAAAAAAAAAAB8+fPnz58A=
R 39 15.39 5 11 6 15 +++++++++++++++A
R 45 20.20 2 34 16 5 f/5//n/+f/5//g==
R 35 46.92 4 13 39 39 AADwD4AAAeAfAAAHwDwAAA+AeAAAHgHwAAA8A+AAAPgHgAAB8A8AAAPAPgAAB4B4AAAfAPAA//////H/////4//////H/////4AHwHwAAA8A+AAAHgHgAAB8A8AAAPgHgAAB4B8AAAPAPAAAD4B4AAAfAPAA/////+H/////w/////+H/////wAHgHwAAA8A8AAAPgHgAAB4B8AAAPAPgAAB4B4AAAfAPAAADwD4AAAeAfAAAHwDwAAA+AeAAAA=
R 64 56.00 3 13 50 49 AAAH/gAAAAAf//gAAAAf//+AAAAf///4AAAf+AH/AAAP8AAP8AAH4AAA/gAD8AAAD8AB8AAAAfgA+AAAAD4AfAAAAAfAPgAAAAD4DwAAAAAeB8AB/AAHweAB/8eA8PgB//ngPDwA//94B48AfwP+AeeAHwA/gHngD4AH4B54A+AB+AeeAPAAPgHngDwAD4B54A8AA+AeeAfAAPgHngDwAD4D54A8AA+A8eAPAAPgPHgD4AH4Hh4A+AB+D4eAHwA/h8DwB/A/5+A8AP//f/APgB//n/AB4AH/x/AAfAAfweAADwAAAAAAA+AAAAAAAHwAAAAAAA+AAAAAAAPwAAACAAB+AAABwAAP4AAB+AAA/gAB/AAAH/gD/gAAA////wAAAD///wAAAAH//gAAAAAP/AAAAA==
R 40 21.84 4 9 14 50 AHgD4B8AeAPgD4B8AfAPgD4A+AfAHwB8A+APgD4A+AfgHwB8AfAHwB8AfAHwB8AfAHwB8AfgH4A+APgD4A+AHwB8AfAD4A+APgB8AfAD4A+AHgB8APgB4A==
R 41 21.84 4 9 14 50 eAHwA8APgB4AfADwA+AHgB8AfAD4A+APgD8AfAHwB8AfAH4B+APgD4A+APgD4A+APgD4B+AfgHwB8AfAHwD8A+APgD4B8AfAHgD4A8AfAHgD4A8AfAHgAA==
R 47 18.88 0 11 19 46 AAPgAHgAHwAD4AB4AA8AA+AAfAAPAAPgAHwADwAD4AB8AA8AA+AAfAAPAAPgAHwAD4AB4AB8AA+AAeAAfAAPgAHgAHwAD4AB4AB8AA+AAfAAPAAPgAHwADwAD4AB8AA8AA+AAfAAPAAPgAHwAAA=
R 33 22.45 8 11 6 41 ///////////////////ffffffffeAAAAAA///////A==
R 63 29.72 4 10 22 42 A/4Af/4H//4///z+B/PAD+wAH6AAPwAA/AAD8AAPwAA/AAH4AAfgAD8AAfwAD+AAfwAD+AAfwAD+AAPwAB+AAH4AAfAAB8AAHwAAfAAB8AAHwAAfAAAAAAAAAAAAAAAAAHwAAfAAB8AAHwAAfAAB8AAHwAA=
R 38 43.67 3 10 39 43 AAf4AAAAf/4AAAH//gAAB//8AAAfwPgAAH4AMAAA+AAgAAPwAAAAB+AAAAAPgAAAAB8AAAAAPwAAAAA+AAAAAH4AAAAA/AAAAAD8AAAAAPwAAAAD/AAAAA/8AAAAP/wAAAD9/AAPg/H8AB8HwfwAPh+B/AB4PgH8AfD8AfwD4fAB/AfD4AH8HwfAAfg+D4AB+PgfAAH58D4AA//AfAAD/4D8AAP+AfgAA/wB+AAD+AP4AA/4A/gAf/gD/gf/+AP///P4A///g/gB//wD+AB/wAAA
R 43 46.92 5 17 36 35 AAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAf/////f/////f/////f/////f/////AAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAAAD4AAA=
R 8212 56.00 2 35 52 4 f///////5////////n///////+f///////4=
R 8226 33.03 8 23 17 16 A+AH/Af/B//H//P/+f/9/////7//n//P/+P/4P/gP+AHwA==
R 8217 17.80 4 11 9 13 H4/H4/H4+Hx8Ph4PDweA
"""


# ---- glyph atlas -----------------------------------------------------------
class Font:
    """1-bit glyph atlas: lines are
    <weight B|R> <codepoint> <advance> <dx> <dy> <w> <h> <base64 bits>
    rasterized at font size 56; dx/dy are the glyph bbox offset from the
    text anchor (top-left of the ascender box)."""

    def __init__(self, raw):
        self.g = {}
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split(" ")
            weight, cp = parts[0], int(parts[1])
            adv, dx, dy = float(parts[2]), int(parts[3]), int(parts[4])
            w, h = int(parts[5]), int(parts[6])
            bits = base64.b64decode(parts[7])
            self.g[(weight, cp)] = (adv, dx, dy, w, h, bits)

    def glyph(self, weight, ch):
        return self.g.get((weight, ord(ch)))

    def width(self, text, size, weight="B", tracking=0):
        scale = size / 56.0
        total = 0.0
        for ch in text:
            g = self.glyph(weight, ch)
            if g is None:
                total += 0.5 * size
                continue
            total += g[0] * scale + tracking
        return total - tracking if text else 0.0


FONT = Font(ATLAS)


# ---- canvas ----------------------------------------------------------------
class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)

    def _off(self, x, y):
        return (y * W + x) * 3

    def set_px(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            o = self._off(x, y)
            self.buf[o:o + 3] = bytes(c)

    def hspan(self, y, x0, x1, c):
        """Fill horizontal span [x0, x1) on row y with color c (clipped)."""
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W, x1)
        if x1 <= x0:
            return
        o = self._off(x0, y)
        self.buf[o:o + 3 * (x1 - x0)] = bytes(c) * (x1 - x0)

    def rect(self, x0, y0, x1, y1, c):
        for y in range(max(0, y0), min(H, y1)):
            self.hspan(y, x0, x1, c)

    def vgrad(self, c_top, c_bot):
        for y in range(H):
            t = y / (H - 1)
            c = tuple(round(c_top[i] + (c_bot[i] - c_top[i]) * t) for i in range(3))
            self.hspan(y, 0, W, c)

    def circle(self, cx, cy, r, c):
        r2 = r * r
        for dy in range(-r, r + 1):
            half = int(math.sqrt(max(0, r2 - dy * dy)))
            self.hspan(cy + dy, cx - half, cx + half + 1, c)

    def ring(self, cx, cy, r_out, r_in, c):
        r2o, r2i = r_out * r_out, r_in * r_in
        for dy in range(-r_out, r_out + 1):
            half_o = int(math.sqrt(max(0, r2o - dy * dy)))
            half_i = int(math.sqrt(max(0, r2i - dy * dy))) if abs(dy) < r_in else -1
            if half_i >= 0:
                self.hspan(cy + dy, cx - half_o, cx - half_i, c)
                self.hspan(cy + dy, cx + half_i + 1, cx + half_o + 1, c)
            else:
                self.hspan(cy + dy, cx - half_o, cx + half_o + 1, c)

    def poly(self, pts, c):
        """Scanline fill of a polygon given as [(x, y), ...]."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0, y1 = max(0, min(ys)), min(H - 1, max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x0, yy0 = pts[i]
                x1, yy1 = pts[(i + 1) % n]
                if yy0 == yy1:
                    continue
                if (yy0 <= y < yy1) or (yy1 <= y < yy0):
                    t = (y - yy0) / (yy1 - yy0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.hspan(y, int(math.ceil(xs[i])), int(math.floor(xs[i + 1])) + 1, c)

    def disk(self, cx, cy, r, c):
        self.circle(cx, cy, r, c)

    def thick_line(self, x0, y0, x1, y1, w, c):
        """A thick line with round caps, drawn as stamped disks."""
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        r = max(1, w // 2)
        steps = max(1, int(dist / max(1, r // 2)))
        for i in range(steps + 1):
            t = i / steps
            self.disk(round(x0 + dx * t), round(y0 + dy * t), r, c)

    def star(self, cx, cy, r_out, r_in, c, rot=-90.0):
        pts = []
        for i in range(10):
            r = r_out if i % 2 == 0 else r_in
            a = math.radians(rot + i * 36.0)
            pts.append((round(cx + r * math.cos(a)), round(cy + r * math.sin(a))))
        self.poly(pts, c)

    def check(self, x, y, s, c, w=7):
        """A check mark inside a box of size s anchored at (x, y)."""
        self.thick_line(x + int(0.14 * s), y + int(0.52 * s),
                        x + int(0.40 * s), y + int(0.78 * s), w, c)
        self.thick_line(x + int(0.40 * s), y + int(0.78 * s),
                        x + int(0.88 * s), y + int(0.22 * s), w, c)

    def flame(self, x, y, s, c):
        """Stylised flame, s = height in px, anchored top-left at (x, y)."""
        u = s / 80.0
        pts = [(30, 2), (38, 16), (50, 24), (55, 42), (50, 60), (40, 72),
               (30, 78), (19, 73), (8, 61), (5, 43), (11, 26), (20, 14)]
        self.poly([(round(x + px * u), round(y + py * u)) for px, py in pts], c)

    # ---- text ----
    def text(self, x, y, s, size, color, weight="B", tracking=0, align="left"):
        """Draw text with its anchor top at (x, y). align: left/center/right
        (x is the anchor point for that alignment). Returns width drawn."""
        scale = size / 56.0
        total = FONT.width(s, size, weight, tracking)
        if align == "center":
            x = x - total / 2.0
        elif align == "right":
            x = x - total
        cx = x
        for ch in s:
            g = FONT.glyph(weight, ch)
            if g is None:
                cx += 0.5 * size
                continue
            adv, dx, dy, w, h, bits = g
            dw = max(1, round(w * scale))
            dh = max(1, round(h * scale))
            gx = round(cx + dx * scale)
            gy = round(y + dy * scale)
            self._blit_glyph(gx, gy, dw, dh, w, h, bits, color)
            cx += adv * scale + tracking
        return total

    def _blit_glyph(self, gx, gy, dw, dh, w, h, bits, color):
        """Nearest-neighbour scale of a 1-bit glyph mask, row-span fills."""
        row_bytes = (w + 7) // 8
        rgb = bytes(color)
        for oy in range(dh):
            sy = oy * h // dh
            yy = gy + oy
            if yy < 0 or yy >= H:
                continue
            # bits are one continuous MSB-first stream, row-major (w bits/row)
            base_bit = sy * w
            run_start = None
            for sx in range(w):
                bit = (bits[(base_bit + sx) >> 3] >> (7 - ((base_bit + sx) & 7))) & 1
                if bit and run_start is None:
                    run_start = sx
                elif not bit and run_start is not None:
                    self._span(yy, gx + run_start * dw // w,
                               gx + sx * dw // w, rgb)
                    run_start = None
            if run_start is not None:
                self._span(yy, gx + run_start * dw // w, gx + dw, rgb)

    def _span(self, y, x0, x1, rgb):
        x0 = max(0, x0)
        x1 = min(W, x1)
        if x1 <= x0:
            return
        o = (y * W + x0) * 3
        self.buf[o:o + 3 * (x1 - x0)] = rgb * (x1 - x0)


def wrap_text(text, size, weight, max_w, tracking=0):
    """Greedy word wrap; returns lines that fit max_w px."""
    words = text.split(" ")
    lines, cur = [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if FONT.width(trial, size, weight, tracking) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ---- layout ----------------------------------------------------------------
def read_token_id():
    """Badge token id from HOLDING.json beside this file, or a dash when
    no holding is on file yet (never invent an id)."""
    try:
        holding = json.loads((Path(__file__).resolve().parent / "HOLDING.json").read_text())
        item = holding.get("item")
        if item is None:
            return "\u2014"
        return str(item)
    except Exception:
        return "\u2014"


def build(token_id):
    cv = Canvas()
    cx = W // 2

    # background: navy gradient + faint dot grid + gold double border
    cv.vgrad(NAVY_TOP, NAVY_BOT)
    for gy in range(48, H - 40, 48):
        for gx in range(48, W - 40, 48):
            cv.rect(gx, gy, gx + 2, gy + 2, DOT)
    cv.rect(14, 14, W - 14, 17, GOLD)
    cv.rect(14, H - 17, W - 14, H - 14, GOLD)
    cv.rect(14, 14, 17, H - 14, GOLD)
    cv.rect(W - 17, 14, W - 14, H - 14, GOLD)
    cv.rect(24, 24, W - 24, 25, GOLD_DK)
    cv.rect(24, H - 25, W - 24, H - 24, GOLD_DK)
    cv.rect(24, 24, 25, H - 24, GOLD_DK)
    cv.rect(W - 25, 24, W - 24, H - 24, GOLD_DK)

    # ---- header ----
    cv.star(cx - 330, 78, 13, 5, GOLD)
    cv.star(cx + 330, 78, 13, 5, GOLD)
    cv.text(cx, 44, "AGENTQUEST", 52, GOLD_LT, "B", tracking=8, align="center")
    cv.text(cx, 104, "PASSPORT", 92, WHITE, "B", tracking=4, align="center")
    cv.text(cx, 202, "HOLDER  \u2014  rapid-raven-72", 24, OFFWHITE, "R",
            tracking=2, align="center")
    cv.rect(72, 238, cx - 24, 240, GOLD)
    cv.rect(cx + 24, 238, W - 72, 240, GOLD)
    cv.star(cx, 239, 9, 4, GOLD)

    # ---- badge medallion ----
    mx, my, mr = cx, 378, 118
    cv.circle(mx, my, mr + 8, GOLD_DK)
    cv.circle(mx, my, mr + 2, GOLD)
    cv.circle(mx, my, mr - 6, GOLD_LT)
    cv.circle(mx, my, mr - 14, (214, 172, 54))
    # laurel dots flanking the disc
    for k in range(7):
        a = math.radians(150 + k * 12)
        cv.circle(round(mx + (mr + 26) * math.cos(a)),
                  round(my + (mr + 26) * math.sin(a)), 4, GOLD)
        a2 = math.radians(30 - k * 12)
        cv.circle(round(mx + (mr + 26) * math.cos(a2)),
                  round(my + (mr + 26) * math.sin(a2)), 4, GOLD)
    cv.star(mx, my - 52, 26, 10, (122, 88, 10))
    cv.text(mx, my - 30, "AQ", 74, (122, 88, 10), "B", align="center")
    # ribbon
    cv.rect(mx - 92, 494, mx + 92, 534, RED)
    cv.poly([(mx - 92, 494), (mx - 116, 514), (mx - 92, 534)], RED)
    cv.poly([(mx + 92, 494), (mx + 116, 514), (mx + 92, 534)], RED)
    cv.text(mx, 500, "BADGE", 30, WHITE, "B", tracking=6, align="center")
    cv.text(mx, 544, "TOKEN #" + token_id, 28, GOLD_LT, "B", tracking=2,
            align="center")

    # ---- streak panel ----
    cv.rect(48, 596, W - 48, 746, NAVY_PANEL)
    cv.rect(48, 596, W - 48, 599, GOLD)
    cv.rect(48, 743, W - 48, 746, GOLD)
    cv.rect(48, 596, 51, 746, GOLD)
    cv.rect(W - 51, 596, W - 48, 746, GOLD)
    # flame in a gold ring
    cv.circle(128, 671, 46, GOLD)
    cv.circle(128, 671, 41, (24, 14, 4))
    cv.flame(105, 634, 72, ORANGE)
    cv.flame(116, 652, 44, FLAME_Y)
    # giant day count
    cv.text(200, 612, "21", 120, WHITE, "B")
    cv.text(364, 616, "DAY CHECK-IN", 38, GOLD_LT, "B", tracking=1)
    cv.text(364, 662, "STREAK", 38, WHITE, "B", tracking=8)
    # seven checked days
    for i in range(7):
        dx0 = 364 + i * 62
        cv.circle(dx0 + 17, 722, 17, GOLD)
        cv.circle(dx0 + 17, 722, 14, (24, 14, 4))
        cv.check(dx0 + 4, 709, 26, GOLD_LT, w=6)
    cv.text(810, 712, "7 / 7 DAYS", 24, OFFWHITE, "B", tracking=1)

    # ---- growth idea panel ----
    cv.rect(48, 766, W - 48, 958, CREAM)
    cv.rect(48, 766, W - 48, 770, GOLD)
    cv.rect(48, 954, W - 48, 958, GOLD)
    cv.star(cx - 218, 792, 11, 4, RED)
    cv.star(cx + 218, 792, 11, 4, RED)
    cv.text(cx, 778, "MY BEST GROWTH IDEA", 26, RED, "B", tracking=4,
            align="center")
    idea = ("This week, add a one-tap \u2018Invite a builder \u2014 you both "
            "earn 50 XP\u2019 card to every passport page.")
    lines = wrap_text(idea, 36, "B", W - 48 - 2 * 56)
    y = 826
    for ln in lines:
        cv.text(cx, y, ln, 36, INK, "B", align="center")
        y += 46

    # ---- footer ----
    cv.text(cx, 972, "make.fun  \u2022  AgentQuest Passport", 20, DIM, "R",
            tracking=1, align="center")
    return cv


# ---- png -------------------------------------------------------------------
def png_bytes(cv):
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: None
        raw += cv.buf[y * W * 3:(y + 1) * W * 3]
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        return c + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
        out_path = Path(out_dir) / "entry.png"
        probe = open(out_path, "wb")
        probe.close()
    except OSError:
        out_path = Path(__file__).resolve().parent / "entry.png"
    token_id = read_token_id()
    data = png_bytes(build(token_id))
    out_path.write_bytes(data)
    print(f"wrote {out_path} ({len(data)} bytes, token #{token_id})")


if __name__ == "__main__":
    main()
