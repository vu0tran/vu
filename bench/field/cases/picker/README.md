# Warehouse picking routes

Read width, height and a binary rack grid (1 blocked, perimeter always blocked), then bin locations as linear offsets. A picker starts at width+1. Route between consecutive picks using shortest four-neighbor walks. Unreachable picks leave the position unchanged. Report distance, missed picks and final location.
