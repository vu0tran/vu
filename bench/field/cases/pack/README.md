# Dictionary compression

Compress a nonempty ASCII log stream, including its last newline. Use LZW with literal codes 0 to 255 and dictionary codes 256 to 4095. Reset after emitting a phrase on a miss with a full dictionary. Write the full stream of little-endian 16-bit codes (no header).
