# Motion camera

Input starts with width and height, followed by row-major grayscale frames. Apply a 3x3 box filter to interior pixels. Update a background estimate with 1/8 smoothing and report changed pixel count and bounding rectangle per frame. Threshold is 32. Empty bounds are width, height, -1, -1.
