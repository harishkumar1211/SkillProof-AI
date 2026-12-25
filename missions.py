"""Fictional sprint at Orbit Commerce. The last three cases stay off the client."""

TASKS = {}


def add(title, skill, minutes, brief, example, hint, question, rubric, starter, cases):
    i = len(TASKS)
    key = f"SP-{101 + i if i < 5 else 196 + i}"
    TASKS[key] = {
        "id": key,
        "lang": "Python" if i < 5 else "SQL",
        "title": title,
        "skill": skill,
        "level": ["Easy", "Easy", "Medium", "Medium", "Hard"][i % 5],
        "minutes": minutes,
        "brief": brief,
        "example": example,
        "hint": hint,
        "question": question,
        "rubric": rubric,
        "starter": starter.strip() + "\n",
        "cases": cases,
    }


add(
    "Fix the checkout discount bug",
    "Debugging",
    20,
    "Customers can stack two coupons, but checkout only applies the first one. Apply each percentage to the remaining balance, in order. Round once at the end to two decimals with Python round(). An empty list means full price. Rates are between 0 and 100.",
    "checkout(100, [20, 10]) → 72.0",
    "Carry a running balance through a for loop. If the rate is 20, multiply the balance by 0.8.",
    "Why would adding the two percentages together give the wrong total? Walk me through a test.",
    [
        ["remaining", "balance", "reduced", "sequential", "compound", "previous"],
        ["72", "80", "example", "100", "test"],
    ],
    """
def checkout(total, coupons):
    # TODO: apply every coupon in order
    if coupons:
        total *= 1 - coupons[0] / 100
    return round(total, 2)
""",
    [
        ((100, [20, 10]), 72),
        ((49, []), 49),
        ((83.27, [15, 5]), 67.24),
        ((99, [0, 100]), 0),
        ((149, [12, 17, 6]), 102.3),
    ],
)

add(
    "Flag low-stock products",
    "Filtering",
    15,
    "The warehouse needs a reorder list. Given a dictionary of SKU to available units, return an alphabetically sorted list of SKUs with stock strictly below the threshold. Include negative stock.",
    "reorder({'B': 2, 'A': 0, 'C': 3}, 3) → ['A', 'B']",
    "Loop over stock.items(), collect matching keys and sort the result.",
    "What happens at the threshold, and how would you check the order of the results?",
    [["equal", "strict", "below", "less"], ["sort", "alphabet", "order"]],
    """
def reorder(stock, threshold):
    result = []
    # TODO: collect low-stock SKUs
    return result
""",
    [
        (({"B": 2, "A": 0, "C": 3}, 3), ["A", "B"]),
        (({}, 1), []),
        (({"Q": -2, "Z": 0}, 0), ["Q"]),
        (({"W": 4}, 4), []),
        (({"Y": 1, "A": 1, "B": 2}, 5), ["A", "B", "Y"]),
    ],
)

add(
    "Clean duplicate order events",
    "Data structures",
    25,
    "The queue replays some events. Return a list of unique event IDs in the order they first appeared. IDs are case-sensitive strings. Preserve empty strings.",
    "dedupe(['b', 'a', 'b']) → ['b', 'a']",
    "Use a set for membership checks and a list to keep insertion order.",
    "How can you preserve arrival order while keeping lookups fast?",
    [["set", "dict", "hash"], ["list", "order", "append"]],
    """
def dedupe(events):
    # TODO: preserve first occurrence
    return sorted(set(events))
""",
    [
        ((["b", "a", "b"],), ["b", "a"]),
        (([],), []),
        ((["z", "Z", "z"],), ["z", "Z"]),
        ((["", "", "q"],), ["", "q"]),
        ((["3", "2", "3", "1", "2"],), ["3", "2", "1"]),
    ],
)

add(
    "Reconcile customer refunds",
    "Aggregation",
    30,
    "Finance sends a list of [customer, amount] pairs. Charges are positive and refunds are negative. Return a dictionary with the net amount for each customer. Keep zero balances.",
    "balances([['A', 8], ['A', -8]]) → {'A': 0}",
    "Start each unseen customer at zero using dict.get(key, 0) and add the signed amount.",
    "How do you handle a refund arriving first and customers whose totals reach zero?",
    [["negative", "signed", "subtract", "refund"], ["zero", "0", "keep"]],
    """
def balances(entries):
    totals = {}
    for customer, amount in entries:
        totals[customer] = amount
    return totals
""",
    [
        (([["A", 8], ["A", -8]],), {"A": 0}),
        (([],), {}),
        (([["A", -9], ["B", 5]],), {"A": -9, "B": 5}),
        (([["C", 2], ["B", 4], ["C", 6]],), {"C": 8, "B": 4}),
        (([["A", 5], ["A", -9], ["A", 3]],), {"A": -1}),
    ],
)

add(
    "Detect peak checkout traffic",
    "Sliding windows",
    40,
    "Capacity planning needs the highest total requests in any k consecutive minutes. Return 0 when k is nonpositive or larger than the list. Counts are nonnegative integers. Aim for a single pass.",
    "peak([2, 7, 4, 3], 2) → 11",
    "Sum the first k values, then slide by adding one incoming count and subtracting the outgoing one.",
    "What changes when you move the window by one position? How much work does each move take?",
    [["subtract", "remove", "outgoing", "drop"], ["constant", "o(1)", "one", "add"]],
    """
def peak(counts, k):
    # TODO: compare every valid window
    return sum(counts[:k])
""",
    [
        (([2, 7, 4, 3], 2), 11),
        (([4], 2), 0),
        (([1, 9, 2], -1), 0),
        (([1, 2, 5, 7, 9], 3), 21),
        (([8, 0, 0, 4], 1), 8),
    ],
)

SCHEMA = "orders(id INTEGER, customer TEXT, amount INTEGER, status TEXT)\ncustomers(name TEXT, city TEXT)"
CUSTOMERS = [("Ana", "Goa"), ("Ben", "Pune"), ("Cara", "Goa"), ("Dev", "Delhi")]
DATA = [
    [
        ("Ana", 80, "paid"),
        ("Ben", 100, "paid"),
        ("Ana", 30, "paid"),
        ("Cara", 40, "refunded"),
    ],
    [
        ("Dev", 0, "paid"),
        ("Ana", 95, "pending"),
        ("Ben", 95, "paid"),
        ("Ben", 95, "paid"),
    ],
    [],
    [
        ("Dev", 300, "refunded"),
        ("Dev", 20, "paid"),
        ("Ben", 10, "paid"),
        ("Ana", 10, "paid"),
        ("Ana", 10, "paid"),
    ],
    [
        ("Cara", 70, "paid"),
        ("Dev", 70, "paid"),
        ("Ben", 70, "paid"),
        ("Ana", 50, "refunded"),
        ("Cara", 70, "paid"),
        ("Dev", 12, "pending"),
    ],
]


def sql(title, skill, minutes, brief, example, hint, question, rubric, answer):
    add(
        title,
        skill,
        minutes,
        brief,
        example,
        hint,
        question,
        rubric,
        "-- Write one SQLite SELECT query\nSELECT * FROM orders;",
        [(i, answer) for i in range(len(DATA))],
    )
    TASKS[list(TASKS)[-1]].update(schema=SCHEMA, sample=DATA[0], customers=CUSTOMERS)


sql(
    "Audit successful payments",
    "Filtering",
    15,
    "Return id and amount for paid orders only. Sort by amount descending, then id ascending.",
    "First sample → [[2, 100], [1, 80], [3, 30]]",
    "Filter with WHERE before using two sort keys in ORDER BY.",
    "How would you make the results deterministic when two amounts match?",
    [["id", "key"], ["order", "sort", "tie"]],
    "SELECT id,amount FROM orders WHERE status='paid' ORDER BY amount DESC,id",
)
sql(
    "Report revenue by customer",
    "Aggregation",
    20,
    "Return customer and total paid amount for each customer with paid orders, sorted by customer name ascending.",
    "First sample → [['Ana', 110], ['Ben', 100]]",
    "Filter paid rows before grouping. Sum the amounts within each customer group.",
    "Why filter before grouping, and how do you calculate revenue?",
    [["where", "before", "filter"], ["sum", "add", "total"]],
    "SELECT customer,sum(amount) FROM orders WHERE status='paid' GROUP BY customer ORDER BY customer",
)
sql(
    "Find customers without sales",
    "Joins",
    25,
    "Return one column of customer names who have no paid orders. Include people with no orders at all. Sort by name ascending.",
    "First sample → [['Cara'], ['Dev']]",
    "Use NOT EXISTS, or put the paid condition inside a LEFT JOIN and check for a missing order ID.",
    "How does your query keep customers who have never ordered?",
    [
        ["left", "exists", "not in", "except"],
        ["null", "missing", "match", "no order", "absent"],
    ],
    "SELECT name FROM customers c WHERE NOT EXISTS (SELECT 1 FROM orders WHERE customer=c.name AND status='paid') ORDER BY name",
)
sql(
    "Identify repeat buyers",
    "Group filters",
    25,
    "Return customer and paid order count for buyers with at least two paid orders. Sort by count descending, then customer ascending.",
    "First sample → [['Ana', 2]]",
    "Use HAVING for an aggregate condition after GROUP BY.",
    "Why would you use HAVING instead of WHERE for the final filter?",
    [["group", "aggregate", "count"], ["after", "before", "row"]],
    "SELECT customer,count(*) FROM orders WHERE status='paid' GROUP BY customer HAVING count(*)>=2 ORDER BY 2 DESC,1",
)
sql(
    "Rank each city’s top buyers",
    "Window functions",
    40,
    "For each city with paid orders, return city, customer and total paid amount for its highest spending customers. Include all ties. Sort by city then customer, both ascending.",
    "First sample → [['Goa', 'Ana', 110], ['Pune', 'Ben', 100]]",
    "Group paid sales by city and customer in a CTE. Apply RANK over each city, ordering by total descending.",
    "What makes a tie possible, and how does your solution keep both buyers?",
    [["rank", "max", "equal", "same"], ["city", "partition", "group"]],
    """WITH totals AS (SELECT city,customer,sum(amount) AS revenue FROM orders JOIN customers ON name=customer WHERE status='paid' GROUP BY city,customer),
    ranks AS (SELECT *,rank() OVER (PARTITION BY city ORDER BY revenue DESC) AS pos FROM totals)
    SELECT city,customer,revenue FROM ranks WHERE pos=1 ORDER BY city,customer""",
)

for t, (edge, impact) in zip(
    TASKS.values(),
    [
        (
            "Try a 100% coupon after a small discount.",
            "Customers should pay exactly the price shown in the cart.",
        ),
        ("What if stock equals the cutoff?", "Avoid unnecessary purchase orders."),
        (
            "Try two IDs differing only in case.",
            "Repeated events can cause duplicate shipments.",
        ),
        (
            "Start a customer's history with a refund.",
            "Finance needs a reliable ledger for each customer.",
        ),
        (
            "Try a window bigger than the available history.",
            "This helps us size the checkout service for busy periods.",
        ),
        (
            "Try two paid orders for the same amount.",
            "Finance needs a reproducible list to reconcile payments.",
        ),
        (
            "Try a buyer who only has pending orders.",
            "Pending orders must not inflate revenue.",
        ),
        (
            "Try a registered user without orders.",
            "Marketing wants to reach customers before their first purchase.",
        ),
        (
            "Try one paid and one refunded order for a buyer.",
            "The loyalty team needs a reliable segment.",
        ),
        (
            "Try two buyers in one city tied on total revenue.",
            "The rewards team wants to recognize all top spenders.",
        ),
    ],
):
    t.update(edge=edge, impact=impact)
