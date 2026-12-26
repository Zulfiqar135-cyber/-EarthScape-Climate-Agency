#!/usr/bin/env python3
import sys

def mapper():
    for line in sys.stdin:
        line = line.strip()
        parts = line.split(",")
        if len(parts) >= 3 and parts[0] != "Station":
            station = parts[0]
            try:
                temp = float(parts[2])
                print(f"{station}\t{temp}")
            except ValueError:
                continue

def reducer():
    current_station = None
    total_temp = 0.0
    count = 0

    for line in sys.stdin:
        station, temp = line.strip().split("\t")
        temp = float(temp)

        if current_station == station:
            total_temp += temp
            count += 1
        else:
            if current_station:
                avg = total_temp / count
                print(f"{current_station}\tAvg_Temp: {avg:.2f} C\tRecords: {count}")
            current_station = station
            total_temp = temp
            count = 1

    if current_station:
        avg = total_temp / count
        print(f"{current_station}\tAvg_Temp: {avg:.2f} C\tRecords: {count}")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "reduce":
        reducer()
    else:
        mapper()
