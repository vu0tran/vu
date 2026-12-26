# Spreadsheet recalculation

Input gives cell count, number of raw inputs, and two earlier dependencies plus a weight per formula cell. Remaining pairs edit raw cells. Recompute affected weighted averages in dependency order after each edit. Emit the last cell and the sum of all cells at each revision.
