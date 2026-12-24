# Earliest arrival planner

Stop count and connection count precede scheduled connections (departure, source, destination, arrival) ordered by departure time. Queries give starting stop, destination and earliest departure. Scan the timetable allowing transfers with no waiting penalty. Report the earliest arrival minute and number of legs, breaking ties by fewer legs at each stop. Unreachable routes return -1 -1.
