"""Deterministic SYNTHETIC catalogue: 30 products (12 e-bikes, 18 parts) with variants."""
BIKES = ["Urban Glide", "Trail Ranger", "City Commuter", "Mountain Volt", "Cargo Hauler", "Fold Express",
         "Gravel Spark", "Road Pulse", "Kids Spark", "Trekking Plus", "Fat Tire Pro", "Speed Pedelec"]
PARTS = [("Battery 500Wh", "battery", 549.0), ("Battery 625Wh", "battery", 699.0), ("Charger 4A", "battery", 89.0),
         ("Brake Pads Set", "brakes", 24.9), ("Disc Rotor 180mm", "brakes", 39.9), ("Hydraulic Brake", "brakes", 129.0),
         ("Chain 11-speed", "drivetrain", 29.9), ("Cassette 11-46", "drivetrain", 79.0), ("Derailleur", "drivetrain", 119.0),
         ("Tire 27.5 x 2.4", "wheels", 44.9), ("Tire 29 x 2.3", "wheels", 49.9), ("Inner Tube", "wheels", 8.9),
         ("Helmet Urban", "accessories", 79.0), ("Front Light 80 lux", "accessories", 59.0), ("Rear Rack", "accessories", 49.0),
         ("Pannier Bag", "accessories", 69.0), ("Frame Lock", "accessories", 54.9), ("Display Upgrade", "electronics", 149.0)]


def catalog():
    items = []
    for i, name in enumerate(BIKES, 1):
        base = 1899 + i * 150
        variants = [{"sku": f"EB-{i:02d}-{s}", "label": f"Frame {s}", "price": float(base + k * 50),
                     "stock": (i * 7 + k * 3) % 15} for k, s in enumerate(["S", "M", "L"])]
        items.append({"id": i, "name": f"E-Bike {name}", "category": "e-bike",
                      "description": f"{250 + (i % 3) * 25} Nm mid motor, {400 + (i % 4) * 125} Wh battery, range up to {60 + i * 5} km.",
                      "variants": variants})
    for j, (name, cat, price) in enumerate(PARTS, 13):
        opts = ["Black", "Silver"] if j % 3 == 0 else ["Standard"]
        variants = [{"sku": f"PT-{j:02d}-{o.upper()}", "label": o, "price": price, "stock": (j * 5 + k * 4) % 25}
                    for k, o in enumerate(opts)]
        items.append({"id": j, "name": name, "category": cat, "description": f"Spare part for e-bikes ({cat}).",
                      "variants": variants})
    return items
