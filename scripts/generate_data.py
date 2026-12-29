"""Generate synthetic NovaMart sales data for PostgreSQL."""

import csv
import os
import random
from datetime import datetime, timedelta
from collections import defaultdict

from faker import Faker

SEED = 42
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")

NUM_CUSTOMERS = 8000
NUM_PRODUCTS = 300
BASE_ORDERS_PER_DAY = 75  # average, before seasonal adjustments
DATA_START = datetime(2022, 1, 1)
DATA_END = datetime(2024, 12, 31)

fake = Faker()
Faker.seed(SEED)
random.seed(SEED)


REGIONS = [
    {"region_id": 1, "region_name": "Northeast", "country": "United States"},
    {"region_id": 2, "region_name": "Southeast", "country": "United States"},
    {"region_id": 3, "region_name": "Midwest", "country": "United States"},
    {"region_id": 4, "region_name": "Southwest", "country": "United States"},
    {"region_id": 5, "region_name": "West Coast", "country": "United States"},
    {"region_id": 6, "region_name": "Mountain", "country": "United States"},
    {"region_id": 7, "region_name": "Mid-Atlantic", "country": "United States"},
    {"region_id": 8, "region_name": "South Central", "country": "United States"},
]

REGION_WEIGHTS = {
    1: 0.18,  # Northeast - high population
    2: 0.16,  # Southeast
    3: 0.14,  # Midwest
    4: 0.10,  # Southwest
    5: 0.20,  # West Coast - highest
    6: 0.05,  # Mountain - lowest
    7: 0.12,  # Mid-Atlantic
    8: 0.05,  # South Central
}

REGION_STATES = {
    1: [
        "New York",
        "Massachusetts",
        "Connecticut",
        "New Hampshire",
        "Vermont",
        "Maine",
        "Rhode Island",
    ],
    2: ["Florida", "Georgia", "North Carolina", "South Carolina", "Virginia", "Tennessee"],
    3: ["Illinois", "Ohio", "Michigan", "Indiana", "Wisconsin", "Minnesota", "Iowa"],
    4: ["Texas", "Arizona", "New Mexico", "Oklahoma"],
    5: ["California", "Oregon", "Washington", "Hawaii"],
    6: ["Colorado", "Utah", "Montana", "Idaho", "Wyoming", "Nevada"],
    7: ["Pennsylvania", "New Jersey", "Maryland", "Delaware", "District of Columbia"],
    8: ["Louisiana", "Mississippi", "Alabama", "Arkansas", "Kentucky"],
}

DEPARTMENTS = [
    {"department_id": 1, "department_name": "Electronics", "budget": 2500000.00},
    {"department_id": 2, "department_name": "Home & Living", "budget": 1800000.00},
    {"department_id": 3, "department_name": "Fashion", "budget": 1500000.00},
    {"department_id": 4, "department_name": "Sports & Outdoors", "budget": 1200000.00},
    {"department_id": 5, "department_name": "Books & Media", "budget": 800000.00},
]

CATEGORIES = [
    # Electronics (dept 1)
    {"category_id": 1, "category_name": "Electronics", "parent_category_id": None},
    {"category_id": 2, "category_name": "Smartphones", "parent_category_id": 1},
    {"category_id": 3, "category_name": "Laptops & Computers", "parent_category_id": 1},
    {"category_id": 4, "category_name": "Audio & Headphones", "parent_category_id": 1},
    {"category_id": 5, "category_name": "Accessories & Cables", "parent_category_id": 1},
    # Home & Living (dept 2)
    {"category_id": 6, "category_name": "Home & Kitchen", "parent_category_id": None},
    {"category_id": 7, "category_name": "Furniture", "parent_category_id": 6},
    {"category_id": 8, "category_name": "Kitchen Appliances", "parent_category_id": 6},
    {"category_id": 9, "category_name": "Home Decor", "parent_category_id": 6},
    # Fashion (dept 3)
    {"category_id": 10, "category_name": "Clothing", "parent_category_id": None},
    {"category_id": 11, "category_name": "Men's Clothing", "parent_category_id": 10},
    {"category_id": 12, "category_name": "Women's Clothing", "parent_category_id": 10},
    # Sports & Outdoors (dept 4)
    {"category_id": 13, "category_name": "Sports & Outdoors", "parent_category_id": None},
    {"category_id": 14, "category_name": "Fitness Equipment", "parent_category_id": 13},
    {"category_id": 15, "category_name": "Outdoor Gear", "parent_category_id": 13},
    # Books & Media (dept 5)
    {"category_id": 16, "category_name": "Books & Media", "parent_category_id": None},
    {"category_id": 17, "category_name": "Books", "parent_category_id": 16},
    {"category_id": 18, "category_name": "Digital Media", "parent_category_id": 16},
]

CATEGORY_DEPT_MAP = {
    2: 1,
    3: 1,
    4: 1,
    5: 1,  # Electronics
    7: 2,
    8: 2,
    9: 2,  # Home & Living
    11: 3,
    12: 3,  # Fashion
    14: 4,
    15: 4,  # Sports & Outdoors
    17: 5,
    18: 5,  # Books & Media
}

# Only child categories have products (not parent categories)
CHILD_CATEGORIES = list(CATEGORY_DEPT_MAP.keys())

CATEGORY_CONFIG = {
    2: {
        "price_range": (299, 1299),
        "margin": (0.15, 0.30),
        "names": [
            "Galaxy Pro {}",
            "iPhone {} Plus",
            "Pixel {} Ultra",
            "OnePlus {}T",
            "Redmi Note {}",
            "Moto Edge {}",
            "Nothing Phone {}",
        ],
    },
    3: {
        "price_range": (499, 2199),
        "margin": (0.12, 0.25),
        "names": [
            "ThinkPad X{}",
            "MacBook Air {}",
            "Surface Pro {}",
            "Dell XPS {}",
            "HP Pavilion {}",
            "Chromebook {}",
            "ASUS ZenBook {}",
        ],
    },
    4: {
        "price_range": (29, 349),
        "margin": (0.25, 0.50),
        "names": [
            "AirPods Pro {}",
            "Sony WH-{}",
            "JBL Tune {}",
            "Bose QC {}",
            "Sennheiser HD {}",
            "Beats Studio {}",
            "AKG K{}",
        ],
    },
    5: {
        "price_range": (5, 49),
        "margin": (0.40, 0.65),
        "names": [
            "USB-C Cable {}ft",
            "Phone Case {}",
            "Screen Protector {}",
            "Wireless Charger {}W",
            "Power Bank {}mAh",
            "Adapter {}",
        ],
    },
    7: {
        "price_range": (149, 899),
        "margin": (0.20, 0.40),
        "names": [
            "Standing Desk {}",
            "Ergonomic Chair {}",
            "Bookshelf {}",
            "TV Stand {}",
            "Coffee Table {}",
            "Storage Cabinet {}",
        ],
    },
    8: {
        "price_range": (39, 299),
        "margin": (0.25, 0.45),
        "names": [
            "Air Fryer {}L",
            "Blender Pro {}",
            "Coffee Maker {}",
            "Instant Pot {}Qt",
            "Toaster Oven {}",
            "Food Processor {}",
        ],
    },
    9: {
        "price_range": (15, 149),
        "margin": (0.35, 0.60),
        "names": [
            "LED Lamp {}",
            "Wall Art {}",
            "Throw Pillow {}",
            "Scented Candle {}",
            "Picture Frame {}",
            "Plant Pot {}",
        ],
    },
    11: {
        "price_range": (19, 129),
        "margin": (0.40, 0.65),
        "names": [
            "Men's T-Shirt {}",
            "Men's Jeans {}",
            "Men's Jacket {}",
            "Men's Hoodie {}",
            "Men's Polo {}",
            "Men's Shorts {}",
        ],
    },
    12: {
        "price_range": (19, 149),
        "margin": (0.40, 0.65),
        "names": [
            "Women's Dress {}",
            "Women's Top {}",
            "Women's Jacket {}",
            "Women's Jeans {}",
            "Women's Blouse {}",
            "Women's Skirt {}",
        ],
    },
    14: {
        "price_range": (29, 499),
        "margin": (0.25, 0.45),
        "names": [
            "Dumbbell Set {}lb",
            "Yoga Mat {}",
            "Resistance Bands {}",
            "Treadmill {}",
            "Exercise Bike {}",
            "Pull-Up Bar {}",
        ],
    },
    15: {
        "price_range": (24, 299),
        "margin": (0.25, 0.45),
        "names": [
            "Camping Tent {}P",
            "Hiking Backpack {}L",
            "Sleeping Bag {}",
            "Water Bottle {}oz",
            "Headlamp {}",
            "Trekking Poles {}",
        ],
    },
    17: {
        "price_range": (8, 35),
        "margin": (0.40, 0.60),
        "names": [
            "The Art of {}",
            "Learning {}",
            "Mastering {}",
            "Introduction to {}",
            "Advanced {}",
            "Complete Guide to {}",
        ],
    },
    18: {
        "price_range": (5, 24),
        "margin": (0.50, 0.75),
        "names": [
            "Audiobook: {}",
            "E-Book: {}",
            "Digital Course: {}",
            "Music Album: {}",
            "Podcast Series: {}",
        ],
    },
}

TOPIC_WORDS = [
    "Python",
    "Data Science",
    "Leadership",
    "Marketing",
    "Design",
    "Photography",
    "Cooking",
    "History",
    "Psychology",
    "Business",
    "Philosophy",
    "Economics",
    "Music Theory",
    "Creative Writing",
    "Machine Learning",
    "Architecture",
    "Gardening",
    "Fitness",
]


def get_seasonal_multiplier(date):
    month = date.month
    day = date.day

    # Black Friday / Cyber Monday window (Nov 20-30)
    if month == 11 and 20 <= day <= 30:
        return 2.5

    # Christmas shopping (Dec 1-23)
    if month == 12 and 1 <= day <= 23:
        return 2.2

    # Post-Christmas sales (Dec 26-31)
    if month == 12 and day >= 26:
        return 1.8

    # New Year sales (Jan 1-15)
    if month == 1 and day <= 15:
        return 1.5

    # Back to school (Aug 1 - Sep 15)
    if (month == 8) or (month == 9 and day <= 15):
        return 1.3

    # Valentine's Day (Feb 7-14)
    if month == 2 and 7 <= day <= 14:
        return 1.2

    # Summer lull (Jun-Jul)
    if month in (6, 7):
        return 0.85

    monthly_adjustments = {
        1: 1.0,
        2: 0.95,
        3: 1.0,
        4: 1.05,
        5: 1.05,
        8: 1.1,
        9: 1.05,
        10: 1.0,
        11: 1.1,
        12: 1.3,
    }
    return monthly_adjustments.get(month, 1.0)


def get_yearly_growth(year):
    growth = {2022: 1.0, 2023: 1.15, 2024: 1.30}
    return growth.get(year, 1.0)


def is_weekend(date):
    return date.weekday() >= 5


def generate_products():
    products = []
    product_id = 1

    category_product_counts = {
        2: 25,
        3: 20,
        4: 25,
        5: 30,  # Electronics: 100
        7: 20,
        8: 25,
        9: 20,  # Home: 65
        11: 25,
        12: 25,  # Fashion: 50
        14: 20,
        15: 20,  # Sports: 40
        17: 30,
        18: 15,  # Books: 45
    }  # Total: 300

    for cat_id, count in category_product_counts.items():
        config = CATEGORY_CONFIG[cat_id]
        dept_id = CATEGORY_DEPT_MAP[cat_id]
        price_low, price_high = config["price_range"]
        margin_low, margin_high = config["margin"]
        name_templates = config["names"]

        for i in range(count):
            template = name_templates[i % len(name_templates)]

            if cat_id in (17, 18):
                topic = TOPIC_WORDS[i % len(TOPIC_WORDS)]
                name = template.format(topic)
            else:
                variant = random.choice(
                    ["Pro", "Elite", "Plus", "Max", "Lite", "SE", "Ultra", "Mini", "XL", "Neo"]
                )
                suffix = str(random.randint(1, 999))
                name = template.format(f"{variant} {suffix}")

            unit_price = round(random.uniform(price_low, price_high), 2)
            margin = random.uniform(margin_low, margin_high)
            cost_price = round(unit_price * (1 - margin), 2)

            products.append(
                {
                    "product_id": product_id,
                    "product_name": name,
                    "category_id": cat_id,
                    "department_id": dept_id,
                    "unit_price": unit_price,
                    "cost_price": cost_price,
                    "is_active": True if random.random() > 0.05 else False,
                }
            )
            product_id += 1

    # Assign popularity weights (Pareto-like: a few products are very popular)
    for p in products:
        p["_popularity"] = random.paretovariate(1.5)

    return products


def generate_customers():
    customers = []
    used_emails = set()

    region_ids = list(REGION_WEIGHTS.keys())
    region_probs = list(REGION_WEIGHTS.values())

    segment_choices = ["Regular"] * 70 + ["Premium"] * 20 + ["Enterprise"] * 10

    total_days = (DATA_END - DATA_START).days
    customers_per_month = defaultdict(int)

    for month_offset in range(36):  # 3 years
        year = 2022 + month_offset // 12
        growth = get_yearly_growth(year)
        base_monthly = NUM_CUSTOMERS / 36
        customers_per_month[month_offset] = int(base_monthly * growth)

    total_planned = sum(customers_per_month.values())
    adjustment = NUM_CUSTOMERS / total_planned

    customer_id = 1
    for month_offset in range(36):
        year = 2022 + month_offset // 12
        month = (month_offset % 12) + 1
        count = max(1, int(customers_per_month[month_offset] * adjustment))

        for _ in range(count):
            if customer_id > NUM_CUSTOMERS:
                break

            region_id = random.choices(region_ids, weights=region_probs, k=1)[0]
            state = random.choice(REGION_STATES[region_id])

            first_name = fake.first_name()
            last_name = fake.last_name()
            base_email = f"{first_name.lower()}.{last_name.lower()}@{fake.free_email_domain()}"
            email = base_email
            counter = 1
            while email in used_emails:
                email = (
                    f"{first_name.lower()}.{last_name.lower()}{counter}@{fake.free_email_domain()}"
                )
                counter += 1
            used_emails.add(email)

            days_in_month = 28 if month == 2 else 30
            day = random.randint(1, min(days_in_month, 28))
            try:
                reg_date = datetime(year, month, day).date()
            except ValueError:
                reg_date = datetime(year, month, 28).date()

            segment = random.choice(segment_choices)

            # Some customers go inactive (more likely for older customers)
            is_active = True
            if year == 2022 and random.random() < 0.15:
                is_active = False
            elif year == 2023 and random.random() < 0.08:
                is_active = False

            customers.append(
                {
                    "customer_id": customer_id,
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": email,
                    "phone": fake.phone_number()[:20],
                    "city": fake.city(),
                    "state": state,
                    "country": "United States",
                    "region_id": region_id,
                    "registration_date": reg_date.isoformat(),
                    "customer_segment": segment,
                    "is_active": is_active,
                }
            )
            customer_id += 1

    return customers[:NUM_CUSTOMERS]


def generate_orders_and_items(customers, products):
    """Create orders, line items and payments together so their totals agree."""
    orders = []
    order_items = []
    payments = []

    order_id = 1
    order_item_id = 1
    payment_id = 1

    customer_ids_by_registration = []
    for c in customers:
        reg_date = datetime.fromisoformat(c["registration_date"])
        customer_ids_by_registration.append(
            (c["customer_id"], reg_date, c["customer_segment"], c["region_id"])
        )

    active_products = [p for p in products if p["is_active"]]
    product_weights = [p["_popularity"] for p in active_products]
    total_weight = sum(product_weights)
    product_weights = [w / total_weight for w in product_weights]

    region_category_boost = {
        1: {2: 1.3, 3: 1.3, 4: 1.2},  # Northeast: electronics
        2: {14: 1.3, 15: 1.3},  # Southeast: sports
        3: {7: 1.2, 8: 1.2},  # Midwest: home
        4: {14: 1.2, 15: 1.4},  # Southwest: outdoors
        5: {2: 1.4, 3: 1.3, 18: 1.3},  # West Coast: tech + digital
        6: {15: 1.5, 14: 1.2},  # Mountain: outdoors
        7: {11: 1.2, 12: 1.2},  # Mid-Atlantic: fashion
        8: {17: 1.2, 9: 1.2},  # South Central: books + decor
    }

    payment_methods = (
        ["credit_card"] * 45
        + ["debit_card"] * 25
        + ["digital_wallet"] * 15
        + ["bank_transfer"] * 10
        + ["buy_now_pay_later"] * 5
    )

    discount_config = {
        "Regular": (0, 10, 0.3),  # max 10%, 30% chance of any discount
        "Premium": (5, 20, 0.5),  # 5-20%, 50% chance
        "Enterprise": (10, 25, 0.7),  # 10-25%, 70% chance
    }

    current_date = DATA_START
    while current_date <= DATA_END:
        seasonal = get_seasonal_multiplier(current_date)
        yearly = get_yearly_growth(current_date.year)
        weekend_boost = 1.15 if is_weekend(current_date) else 1.0

        daily_orders = int(BASE_ORDERS_PER_DAY * seasonal * yearly * weekend_boost)
        daily_orders = max(1, int(daily_orders * random.uniform(0.8, 1.2)))

        # Only customers registered before this date can order
        eligible_customers = [
            (cid, seg, rid)
            for cid, reg, seg, rid in customer_ids_by_registration
            if reg.date() <= current_date.date()
        ]

        if not eligible_customers:
            current_date += timedelta(days=1)
            continue

        for _ in range(daily_orders):
            cust_id, segment, region_id = random.choice(eligible_customers)

            hour = random.choices(
                range(24),
                weights=[1, 1, 1, 1, 1, 2, 3, 4, 5, 6, 7, 7, 7, 7, 6, 6, 7, 7, 7, 6, 5, 4, 3, 2],
                k=1,
            )[0]
            minute = random.randint(0, 59)
            order_datetime = current_date.replace(hour=hour, minute=minute)

            # Recent orders can still be awaiting payment or shipment.
            days_ago = (DATA_END - current_date).days
            if days_ago < 3:
                status = random.choices(
                    ["pending", "processing", "shipped", "delivered"], weights=[30, 30, 30, 10], k=1
                )[0]
            elif days_ago < 10:
                status = random.choices(
                    ["processing", "shipped", "delivered"], weights=[10, 40, 50], k=1
                )[0]
            elif days_ago < 30:
                status = random.choices(
                    ["shipped", "delivered", "returned", "cancelled"], weights=[10, 75, 10, 5], k=1
                )[0]
            else:
                status = random.choices(
                    ["delivered", "returned", "cancelled"], weights=[85, 8, 7], k=1
                )[0]

            num_items = random.choices([1, 2, 3, 4, 5], weights=[40, 30, 15, 10, 5], k=1)[0]

            adjusted_weights = product_weights.copy()
            boosts = region_category_boost.get(region_id, {})
            if boosts:
                for idx, p in enumerate(active_products):
                    if p["category_id"] in boosts:
                        adjusted_weights[idx] *= boosts[p["category_id"]]
                total_w = sum(adjusted_weights)
                adjusted_weights = [w / total_w for w in adjusted_weights]

            selected_products = random.choices(
                active_products, weights=adjusted_weights, k=num_items
            )
            seen_pids = set()
            unique_products = []
            for sp in selected_products:
                if sp["product_id"] not in seen_pids:
                    unique_products.append(sp)
                    seen_pids.add(sp["product_id"])
            if not unique_products:
                unique_products = [random.choice(active_products)]

            order_total = 0.0
            items_for_order = []

            disc_min, disc_max, disc_chance = discount_config[segment]

            for product in unique_products:
                quantity = random.choices([1, 2, 3, 4, 5], weights=[50, 25, 15, 7, 3], k=1)[0]
                # Enterprise buys in larger quantities
                if segment == "Enterprise":
                    quantity = random.choices([2, 5, 10, 20, 50], weights=[30, 30, 20, 15, 5], k=1)[
                        0
                    ]

                sale_price = round(product["unit_price"] * random.uniform(0.95, 1.05), 2)

                if random.random() < disc_chance:
                    discount = round(random.uniform(disc_min, disc_max), 2)
                else:
                    discount = 0.0

                line_total = round(quantity * sale_price * (1 - discount / 100), 2)
                order_total += line_total

                items_for_order.append(
                    {
                        "order_item_id": order_item_id,
                        "order_id": order_id,
                        "product_id": product["product_id"],
                        "quantity": quantity,
                        "unit_price": sale_price,
                        "discount_percent": discount,
                        "line_total": line_total,
                    }
                )
                order_item_id += 1

            order_total = round(order_total, 2)

            orders.append(
                {
                    "order_id": order_id,
                    "customer_id": cust_id,
                    "order_date": order_datetime.strftime("%Y-%m-%d %H:%M:%S"),
                    "status": status,
                    "total_amount": order_total,
                    "region_id": region_id,
                }
            )
            order_items.extend(items_for_order)

            payment_method = random.choice(payment_methods)

            if status == "cancelled":
                pay_status = "failed"
                pay_amount = order_total
            elif status == "returned":
                pay_status = "refunded"
                pay_amount = order_total
            elif status == "pending":
                pay_status = "pending"
                pay_amount = order_total
            else:
                pay_status = "completed"
                pay_amount = order_total

            pay_offset = random.choices([0, 1, 2], weights=[80, 15, 5], k=1)[0]
            pay_date = order_datetime + timedelta(days=pay_offset)

            payments.append(
                {
                    "payment_id": payment_id,
                    "order_id": order_id,
                    "payment_date": pay_date.strftime("%Y-%m-%d %H:%M:%S"),
                    "payment_method": payment_method,
                    "amount": pay_amount,
                    "status": pay_status,
                }
            )
            payment_id += 1
            order_id += 1

        current_date += timedelta(days=1)

    return orders, order_items, payments


def write_csv(filepath, data, fieldnames):
    """Exclude sampling weights and other internal fields from the export."""
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in data:
            filtered = {k: v for k, v in row.items() if not k.startswith("_")}
            writer.writerow(filtered)
    print(f"  Written: {filepath} ({len(data)} rows)")


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print("NovaMart Data Generator")
    print("=" * 50)

    print("\n[1/6] Writing regions...")
    write_csv(
        os.path.join(OUTPUT_DIR, "regions.csv"), REGIONS, ["region_id", "region_name", "country"]
    )

    print("[2/6] Writing departments...")
    write_csv(
        os.path.join(OUTPUT_DIR, "departments.csv"),
        DEPARTMENTS,
        ["department_id", "department_name", "budget"],
    )

    print("[3/6] Writing product categories...")
    categories_out = []
    for c in CATEGORIES:
        row = c.copy()
        if row["parent_category_id"] is None:
            row["parent_category_id"] = ""
        categories_out.append(row)
    write_csv(
        os.path.join(OUTPUT_DIR, "product_categories.csv"),
        categories_out,
        ["category_id", "category_name", "parent_category_id"],
    )

    print("[4/6] Generating products...")
    products = generate_products()
    write_csv(
        os.path.join(OUTPUT_DIR, "products.csv"),
        products,
        [
            "product_id",
            "product_name",
            "category_id",
            "department_id",
            "unit_price",
            "cost_price",
            "is_active",
        ],
    )

    print("[5/6] Generating customers...")
    customers = generate_customers()
    write_csv(
        os.path.join(OUTPUT_DIR, "customers.csv"),
        customers,
        [
            "customer_id",
            "first_name",
            "last_name",
            "email",
            "phone",
            "city",
            "state",
            "country",
            "region_id",
            "registration_date",
            "customer_segment",
            "is_active",
        ],
    )

    print("[6/6] Generating orders, items, and payments...")
    orders, order_items, payments = generate_orders_and_items(customers, products)

    write_csv(
        os.path.join(OUTPUT_DIR, "orders.csv"),
        orders,
        ["order_id", "customer_id", "order_date", "status", "total_amount", "region_id"],
    )

    write_csv(
        os.path.join(OUTPUT_DIR, "order_items.csv"),
        order_items,
        [
            "order_item_id",
            "order_id",
            "product_id",
            "quantity",
            "unit_price",
            "discount_percent",
            "line_total",
        ],
    )

    write_csv(
        os.path.join(OUTPUT_DIR, "payments.csv"),
        payments,
        ["payment_id", "order_id", "payment_date", "payment_method", "amount", "status"],
    )

    print("\n" + "=" * 50)
    print("Generation Complete!")
    print(f"  Regions:          {len(REGIONS)}")
    print(f"  Departments:      {len(DEPARTMENTS)}")
    print(f"  Categories:       {len(CATEGORIES)}")
    print(f"  Products:         {len(products)}")
    print(f"  Customers:        {len(customers)}")
    print(f"  Orders:           {len(orders)}")
    print(f"  Order Items:      {len(order_items)}")
    print(f"  Payments:         {len(payments)}")
    print(f"\nCSV files saved to: {os.path.abspath(OUTPUT_DIR)}")


if __name__ == "__main__":
    main()
