# Quantized sensor classification

Input gives feature, hidden and class counts, then two row-major signed weight matrices and feature vectors. Run a two-layer integer classifier with clipped ReLU after dividing by 32. Output winning class, score and margin over the runner-up. Fixtures use synthetic weights and sensor readings.
