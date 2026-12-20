# Collision simulation

The header gives ticks and square arena width, followed by x y vx vy per equal-mass square of half-width 8. Advance, reflect at walls, bin into 32-unit cells and resolve approaching overlapping pairs in input order within each cell, swapping velocity along the shallowest axis (x wins ties). Print the contact count and final positions and velocities.
