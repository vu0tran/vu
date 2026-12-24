# Fleet dispatch

Input gives vehicle count followed by requests in time order. Each row supplies release time, pickup x/y, drop x/y and maximum wait. Choose the vehicle that can pick up soonest, including existing commitments and Manhattan deadhead travel. Resolve ties by vehicle ID. Reject late pickups. Report accepted and rejected counts, wait, deadhead and final vehicle states.
