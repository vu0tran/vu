# Disk inventory from a metadata snapshot

Read absolute ASCII file paths and logical file sizes separated by spaces. Paths are unique and contain no spaces. Sum bytes and file counts at every ancestor including root. Report the 25 largest directories by bytes with path as the tie-break. This times the in-memory stage after filesystem discovery.
