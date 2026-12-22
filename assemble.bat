@echo off
cd /d "%~dp0"
del game.nes game.map game_labels.txt 2>nul
rem the graphics come from your own dump of the game
if not exist src\chr\chr_0.chr python tools/extract_graphics.py
if errorlevel 1 exit /b 1
if not exist src\chr\chr_1.chr python tools/extract_graphics.py
if errorlevel 1 exit /b 1
ca65 -g src/main.asm -o src/main.o
if errorlevel 1 exit /b 1
ld65 -C config.cfg -Ln game_labels.txt -m game.map -o game.nes src/main.o
