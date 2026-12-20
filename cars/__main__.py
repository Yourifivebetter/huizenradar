import sys, cars
print(cars.refresh(next((a for a in sys.argv[1:] if not a.startswith("--")), None), full="--volledig" in sys.argv))
