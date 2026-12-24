# Incremental build planner

Module count and dependency count precede build durations and dependency pairs (prerequisite, dependent, smaller ID first). Each remaining module ID represents an edit on a clean build. Follow reverse dependencies once per affected module and report invalidated targets, CPU cost and critical path with unlimited workers.
