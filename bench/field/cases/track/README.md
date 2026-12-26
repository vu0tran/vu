# Noisy location reconstruction

The first number gives the candidate count per fix. Each fix has a measured step length and one x y observation-penalty triple per candidate. Viterbi decoding minimizes observation penalties plus three times absolute error in Manhattan step length. Break ties by smaller predecessor, then smaller final index. Output total cost and the recovered coordinate trace.
