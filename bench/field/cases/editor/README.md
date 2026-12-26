# Document editor replay

First line is printable ASCII document text, cursor initially at end. Process one edit per line. L and R move by a clamped count, I inserts the rest of the line, B backspaces, Q reports cursor offset and length. Emit the final document, retaining exact spaces.
