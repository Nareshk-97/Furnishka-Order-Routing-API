# Furnishka Order Routing API

A Flask-based intelligent order-routing system that automatically selects the most suitable driver and truck for delivery orders using fleet availability, vehicle capacity, driver qualifications, depot distance, and operational constraints.

## 1. Project Overview

The Furnishka Order Routing API is designed to automate fleet allocation for delivery operations.

For every incoming order, the system evaluates available drivers and trucks against predefined business rules. It selects the best eligible driver-truck combination or returns an explanation when the order cannot be routed.

### Key Features

- Automated driver and truck allocation.
- Distance calculation using the Haversine formula.
- Driver and vehicle eligibility validation.
- Capacity and vehicle-type validation.
- Temperature-controlled and hazardous-material handling.
- Driver working-hours validation.
- Depot proximity validation.
- Intelligent driver-truck scoring.
- Batch order routing with priority handling.
- Assignment creation, cancellation, and completion.
- SQLite database persistence.
- Idempotent routing requests.
- Input data validation.
- REST API endpoints.
- Automated unit and API tests.

## 2. Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.11 | Backend programming |
| Flask | REST API framework |
| Pandas | CSV data processing |
| NumPy | Data processing support |
| SQLite | Persistent database |
| Pytest | Automated testing |
| Haversine Formula | Geographic distance calculation |
| PowerShell | Development environment |

## 3. Project Structure

```text
order_routing_api/
│
├── data/
│   ├── drivers.csv
│   ├── trucks.csv
│   └── orders.csv
│
├── docs/
│   ├── DATA_DICTIONARY.md
│   └── routing_design.md
│
├── output/
│
├── scripts/
│   └── generate_sample_data.py
│
├── src/
│   ├── __init__.py
│   ├── extract.py
│   ├── data_loader.py
│   ├── validation.py
│   ├── distance.py
│   ├── routing_engine.py
│   ├── database.py
│   ├── routes.py
│   └── main.py
│
├── tests/
│   ├── test_routing.py
│   └── test_api.py
│
├── ASSIGNMENT.md
├── README.md
└── requirements.txt
```

## 4. Installation and Setup

### Prerequisites

- Python 3.11 or later
- pip
- Git

### Step 1: Clone the Repository

```bash
git clone https://github.com/Nareshk-97/Furnishka-Order-Routing-API.git
cd Furnishka-Order-Routing-API
```

### Step 2: Create a Virtual Environment

```bash
python -m venv venv
```

### Step 3: Activate the Virtual Environment

For Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### Step 4: Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### Step 5: Run the Application

```bash
python -m src.main
```

The API will start at:

```text
http://127.0.0.1:5000
```

## 5. Data Sources and Validation

The application loads three CSV datasets:

| Dataset | Description |
|---|---|
| drivers.csv | Driver information, qualifications, depot, and working hours |
| trucks.csv | Truck information, capacity, status, and vehicle capabilities |
| orders.csv | Delivery order details, locations, weight, and special requirements |

### Data Validation

Before routing begins, the application validates the input datasets.

Validation includes:

- Required fields.
- Missing values.
- Duplicate identifiers.
- Valid numeric values.
- Valid operational data.

Invalid records are excluded from the routing process.

### Dataset Validation Results

| Dataset | Total Records | Valid Records | Rejected Records |
|---|---:|---:|---:|
| Drivers | 30 | 30 | 0 |
| Trucks | 32 | 32 | 0 |
| Orders | 30 | 27 | 3 |

The rejected orders include duplicate order identifiers and invalid capacity-related values.

## 6. Routing Business Rules

The routing engine evaluates every potential driver-truck combination against eight mandatory business rules.

| Rule | Description |
|---|---|
| 1. Availability | Driver must be on duty and truck must be available. Neither can already be assigned to another open order. |
| 2. Capacity | Truck must support the order's weight and volume. |
| 3. Temperature Control | Temperature-controlled orders require refrigerated trucks. |
| 4. Hazardous Materials | Hazmat orders require approved trucks and certified drivers. |
| 5. Heavy Motor Vehicle | Trucks with GVW above 7,500 kg require HMV-qualified drivers. |
| 6. Depot Matching | Driver and truck must belong to the same depot. |
| 7. Working Hours | Estimated additional trip hours must not cause the driver's daily hours to exceed 9 hours. |
| 8. Pickup Distance | Pickup location must be within 100 km of the depot. |

If any mandatory rule fails, that driver-truck combination is rejected.

## 7. Distance and Trip-Time Calculation

The application uses the Haversine formula to calculate geographic distances between locations.

### Supported Depots

| Depot Code | Location |
|---|---|
| DEL | Delhi |
| BOM | Mumbai |
| BLR | Bengaluru |
| HYD | Hyderabad |

### Distance Calculation

The total trip distance is calculated as:

```text
Total Distance =
Depot to Pickup Distance + Pickup to Drop Distance
```

### Estimated Trip Time

The application assumes an average travel speed of 40 km/h and adds a 30-minute operational buffer.

```text
Estimated Hours = (Total Distance / 40) + 0.5
```

The estimated hours are checked against the driver's remaining daily working-hour limit.

## 8. Driver-Truck Selection Strategy

After applying all mandatory business rules, the system evaluates eligible driver-truck combinations.

The routing engine uses a scoring approach to select a suitable combination.

### Scoring Factors

1. Remaining truck weight capacity.
2. Remaining truck volume capacity.
3. Driver rating.

The scoring approach considers normalized unused vehicle capacity and a driver-rating penalty.

A lower score represents a better combination.

Only combinations that satisfy all mandatory business rules are considered for selection.

If no valid combination exists, the API returns an unroutable result with reasons explaining the eligibility failures.

## 9. API Endpoints

Base URL:

```text
http://127.0.0.1:5000
```

### Health Check

**GET** `/health`

Checks whether the API is running.

### Get Drivers

**GET** `/drivers`

Returns driver information.

**GET** `/drivers?available=true`

Filters drivers who are on duty.

### Get Trucks

**GET** `/trucks`

Returns truck information.

**GET** `/trucks?available=true`

Filters trucks whose status is available.

### Route an Order

**POST** `/orders/route`

Attempts to assign the most suitable driver and truck to an order.

Request body:

```json
{
  "order_id": "O0002"
}
```

The API returns the routing result, selected driver and truck, estimated trip hours, distance information, and assignment details when successful.

### Batch Order Routing

**POST** `/orders/route-batch`

Routes multiple orders in a single request.

Request body:

```json
{
  "order_ids": [
    "O0004",
    "O0005",
    "O0006"
  ]
}
```

Express orders are processed before standard orders. Orders within the same priority are processed by order ID.

### Get All Assignments

**GET** `/assignments`

Returns the stored assignment records.

### Get Assignment by Order ID

**GET** `/assignments/<order_id>`

Example:

```text
GET /assignments/O0002
```

### Cancel an Assignment

**DELETE** `/assignments/<order_id>`

Cancels an active assignment and releases its driver and truck for future routing.

### Complete an Assignment

**POST** `/assignments/<order_id>/complete`

Marks an active assignment as completed and updates the driver's recorded working hours.

## 10. Database and Persistence

The application uses SQLite for persistent assignment management.

Database location:

```text
output/routing_database.db
```

### Database Tables

| Table | Purpose |
|---|---|
| drivers | Stores driver information |
| trucks | Stores truck information |
| orders | Stores order information |
| assignments | Stores routing and assignment details |

### Assignment Lifecycle

```text
New Order
    |
    v
Eligibility Validation
    |
    v
Driver-Truck Selection
    |
    v
Assignment Created
    |
    +------> Cancelled
    |
    +------> Completed
```

### Persistence Features

- Assignments are stored in SQLite.
- Assignment information remains available after application restarts.
- Existing routing requests are handled idempotently.
- Cancelled assignments release their resources.
- Completed assignments update driver working hours.
- Database transactions help serialize concurrent routing operations.

## 11. Error Handling

The API handles common operational and validation scenarios.

| Scenario | Expected Behavior |
|---|---|
| Missing order ID | HTTP 400 |
| Unknown order | Unroutable result |
| No eligible driver-truck combination | Unroutable result with reasons |
| Existing assignment | Existing result returned for retry |
| Cancelled assignment | Cannot be routed again |
| Invalid cancellation or completion state | HTTP 409 |
| Unknown endpoint | HTTP 404 |

An order that cannot be routed is treated as a valid business outcome rather than a server error.

## 12. Running Automated Tests

Run the complete test suite:

```bash
python -m pytest -v
```

### Test Coverage

The project includes tests for:

- Successful routing.
- Driver availability.
- Truck availability.
- Weight capacity.
- Volume capacity.
- Refrigeration requirements.
- Hazmat truck requirements.
- Hazmat driver certification.
- HMV qualification.
- Depot matching.
- Pickup distance restrictions.
- Driver working-hour restrictions.
- Existing driver and truck assignments.
- Valid hazmat and HMV combinations.
- Routing score calculation.
- Trip-time estimation.
- API health and data endpoints.
- Invalid and unknown order requests.

### Latest Test Results

```text
26 passed in 4.25s
```

All 26 automated tests passed in the latest recorded test run.

## 13. Design Decisions and Assumptions

1. SQLite is used for persistent local storage.
2. The application uses four supported depot locations: Delhi, Mumbai, Bengaluru, and Hyderabad.
3. Haversine distance is used for geographic calculations.
4. Average travel speed is assumed to be 40 km/h.
5. A 30-minute operational buffer is added to estimated trip time.
6. Driver daily working hours must not exceed 9 hours.
7. Pickup locations must be within 100 km of the assigned depot.
8. Express orders receive priority during batch routing.
9. Mandatory business rules are evaluated before scoring.
10. Cancelled assignments release their associated resources.
11. Completed assignments update the driver's recorded working hours.
12. Invalid source records are excluded from routing.

## 14. Future Enhancements

Potential future improvements include:

- Real-time GPS and traffic integration.
- Live fleet tracking.
- Advanced route optimization.
- Driver shift scheduling.
- Redis-based distributed locking.
- PostgreSQL database support.
- Authentication and role-based API access.
- Interactive fleet management dashboard.
- Docker-based deployment.
- Cloud hosting and monitoring.

## 15. Conclusion

The Furnishka Order Routing API provides an automated approach to delivery fleet allocation.

By combining business-rule validation, geographic distance calculations, driver qualifications, truck capacity checks, and persistent assignment management, the system helps identify suitable delivery resources while explaining why an order cannot be routed.

The application is structured as a modular Flask backend with separate components for data extraction, validation, distance calculation, routing logic, database operations, and REST API endpoints.

---

**Project:** Furnishka Order Routing API  
**Backend:** Python and Flask  
**Database:** SQLite  
**Testing:** Pytest
