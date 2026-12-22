-- Playing bot for the MesenCE MCP tools: load_rom, load_cdl, get_cpu_state (starts the CDL), run_lua with keep=true,
-- run_frames, save_cdl. It starts games by itself and looks for the shortest way to blue ghosts, the fruit and dots.
-- It only presses buttons, unless LEVEL_SKIP or LIVES_CHEAT is set.
local TWO_PLAYERS = false       -- choose 2 PLAYERS in the menu
local LEVEL_SKIP = 0            -- > 0: a level ends after about this many frames (to see all levels and intermissions)
local LIVES_CHEAT = false       -- refill the lives

local M, P = emu.memType.nesInternalRam, emu.memType.nesPpuMemory
local GAME_MODE, PLAYER, TWO, DEMO = 0x3F, 0x46, 0x47, 0x48       -- addresses: tools/labels/ram.txt
local LIVES, LEVEL, DOTS, OTHER_LIVES, OTHER_LEVEL = 0x67, 0x68, 0x6A, 0x77, 0x78
local PAC_X, PAC_Y, GHOST_X, FRUIT_X, FRUIT_Y = 0x1A, 0x1C, 0x1E, 0x2E, 0x30
local FRIGHT_MASK, FRIGHT_TIMER, GHOST_STATE, FRUIT_EATEN = 0x88, 0x89, 0xB8, 0x8B
local MODE_PLAY, GHOST_ROAM = 4, 4
local COLS, ROWS, TUNNEL_ROW = 22, 27, 13
local STEP = {up = {0, -1}, left = {-1, 0}, down = {0, 1}, right = {1, 0}}
local ORDER = {"up", "left", "down", "right"}
local f, playFrames, cell, dir, last = 0, 0, -1, "left", ""

local function r(a) return emu.read(a, M) end
local function cellOf(x, y) return ((y - 4) // 8) * COLS + (x - 4) // 8 end

local function neighbor(c, d)
  local x, y = c % COLS + STEP[d][1], c // COLS + STEP[d][2]
  if y == TUNNEL_ROW then x = (x - 1) % (COLS - 1) + 1 end
  if x < 0 or x >= COLS or y < 0 or y >= ROWS then return nil end
  return y * COLS + x
end

local function choose(start)
  local base = (r(PLAYER) & r(TWO)) ~= 0 and 0x2840 or 0x2040
  local function tile(c) return emu.read(base + (c // COLS) * 32 + c % COLS, P) end
  local goal, danger, ghosts = {}, {}, false
  for g = 0, 3 do
    if r(GHOST_STATE + 2 * g) == GHOST_ROAM then
      local c = cellOf(r(GHOST_X + 4 * g), r(GHOST_X + 4 * g + 2))
      if r(FRIGHT_MASK) & (1 << g) ~= 0 and r(FRIGHT_TIMER) < 0x80 then
        goal[c] = true; ghosts = true
      else
        danger[c] = true
        for _, d in ipairs(ORDER) do
          local n = neighbor(c, d)
          if n then
            danger[n] = true
            for _, e in ipairs(ORDER) do local q = neighbor(n, e); if q then danger[q] = true end end
          end
        end
      end
    end
  end
  local fruit = r(FRUIT_X) ~= 0 and r(FRUIT_EATEN) == 0
  if fruit then goal[cellOf(r(FRUIT_X), r(FRUIT_Y))] = true end
  -- first try: a ghost or the fruit; second: any dot; third: the same without looking at the ghosts
  for try = (ghosts or fruit) and 1 or 2, 3 do
    local first, queue, k = {[start] = "-"}, {start}, 1
    while queue[k] do
      local c = queue[k]; k = k + 1
      local t = tile(c)
      if c ~= start and (goal[c] or try > 1 and (t == 1 or t == 2 or t == 3 or t == 9)) then return first[c] end
      for _, d in ipairs(ORDER) do
        local n = neighbor(c, d)
        if n and not first[n] and tile(n) < 16 and (try == 3 or not danger[n]) then
          first[n] = c == start and d or first[c]
          queue[#queue + 1] = n
        end
      end
    end
  end
  return dir
end

emu.addEventCallback(function()
  f = f + 1
  local p = {a=false, b=false, select=false, start=false, up=false, down=false, left=false, right=false}
  if r(DEMO) ~= 0 then                                            -- title: choose and start
    playFrames = 0
    local c = f % 120
    p.select = TWO_PLAYERS and r(TWO) == 0 and c >= 40 and c < 44
    p.start = c >= 80 and c < 84 and (not TWO_PLAYERS or r(TWO) == 1 or r(GAME_MODE) ~= 2)
  elseif r(GAME_MODE) == MODE_PLAY then
    playFrames = playFrames + 1
    local c = cellOf(r(PAC_X), r(PAC_Y))
    if c ~= cell or f % 16 == 0 then cell = c; dir = choose(c) end
    p[dir] = true
    if LEVEL_SKIP > 0 and playFrames % LEVEL_SKIP == 0 and r(DOTS) > 3 then emu.write(DOTS, 2, M) end
    if LIVES_CHEAT and r(LIVES) == 1 then emu.write(LIVES, 3, M) end
  end
  emu.setInput(p, 0)
  emu.setInput(p, 1)
  local s = string.format("mode %d player %d two %d demo %02X lives %d/%d level %d/%d", r(GAME_MODE), r(PLAYER), r(TWO),
                          r(DEMO), r(LIVES), r(OTHER_LIVES), r(LEVEL), r(OTHER_LEVEL))
  if s ~= last then emu.log("f" .. f .. " " .. s .. " dots " .. r(DOTS)); last = s end
end, emu.eventType.inputPolled)
