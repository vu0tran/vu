# Arena server tick replay

The player count precedes one dx, dy, fire triple per player per tick. Move on a 1024-square map, then target the closest living opponent within radius 200 (lowest index wins ties). Shots have a four-tick cooldown. Resolve damage simultaneously. Print the final scoreboard with positions, health and successful shots.
