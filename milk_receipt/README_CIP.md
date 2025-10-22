# CIP (Cleaning-in-Progress) Integration - Milk Receipt Module

## ✅ Overview

The CIP (Cleaning-in-Progress) functionality has been successfully integrated into the **Milk Receipt** module. This integration provides complete tracking and management of tanker cleaning and sterilization processes.

## 📦 What's Included

### New Models

#### 1. **fleet.cip** (`models/fleet_cip.py`)
Main CIP management model with:
- Complete field definitions as per specifications
- State management (draft → in_progress → completed)
- Quality validation constraints
- Automated workflow actions
- Integration with fleet and trip modules

#### 2. **fleet.vehicle** Extension (`models/fleet_vehicle_cip.py`)
Extended fleet.vehicle model with CIP tracking:
- `last_cip_time` - Timestamp of last CIP
- `last_cip_id` - Reference to last CIP record
- `cip_status` - Computed status (clean/sterilization/full_cip)
- `time_since_last_cip` - Hours elapsed since last CIP
- `cip_ids` - One2many to all CIP records
- `cip_count` - Counter for smart button

#### 3. **milk.unloading** Update (`models/unloading.py`)
Enhanced unloading process:
- Automatically sets vehicle to "awaiting_cip" state after unloading
- Posts notification messages
- Seamless workflow transition

### New Views

#### CIP Views (`views/fleet_cip_views.xml`)
- ✅ Tree View with color coding
- ✅ Form View with comprehensive fields
- ✅ Kanban View (mobile-friendly)
- ✅ Search View with filters
- ✅ Actions for CIP management

#### Vehicle CIP Views (`views/fleet_vehicle_cip_views.xml`)
- ✅ Extended vehicle form with CIP Information tab
- ✅ Extended vehicle tree with CIP Status column
- ✅ Smart buttons for quick access
- ✅ CIP history display

### Data Files

#### 1. **CIP Sequence** (`data/cip_sequence.xml`)
- Auto-generates CIP references: `CIP/00001`, `CIP/00002`, etc.

#### 2. **Cron Job** (`data/cip_cron.xml`)
- Runs every 6 hours
- Checks all tanker vehicles
- Updates CIP status automatically
- Posts notifications when action needed

### Menu Structure

```
Milk Receipt (Main Menu)
└── CIP Management
    ├── CIP Records          → All CIP records
    └── Awaiting CIP List    → Vehicles needing CIP
```

## 🚀 Installation & Upgrade

### For New Installation
```bash
# Restart Odoo
sudo systemctl restart odoo

# Update the module
# Apps → Search "Milk Receipt" → Upgrade
```

### For Existing Installations
```bash
# Restart Odoo
sudo systemctl restart odoo

# Upgrade the module
# Apps → Remove Filters → Search "Milk Receipt" → Upgrade
```

## 🎯 Process Flow

### Complete CIP Workflow

```
1. Trip Completed
   ↓
2. QC Check Passed
   ↓
3. Unloading Completed
   │
   ├─→ trip.state = 'awaiting_cip'
   ├─→ vehicle.state = 'awaiting_cip'
   └─→ Notification posted
   ↓
4. Vehicle appears in "Awaiting CIP List"
   ↓
5. CIP Operator creates CIP record
   │
   ├─→ Selects vehicle from awaiting_cip list
   └─→ System auto-fills trip & received_from info
   ↓
6. Log Cleaning Details
   │
   ├─→ DC Number
   ├─→ Dispatch Date
   ├─→ Chemical used
   ├─→ pH level
   └─→ Test results
   ↓
7. Confirm CIP Completion
   │
   ├─→ Validates quality checks
   ├─→ Chemical residue = Negative
   ├─→ Physical check = OK
   └─→ Is CIP Checked = True
   ↓
8. System Updates
   │
   ├─→ vehicle.state = 'available'
   ├─→ vehicle.last_cip_time = current_datetime
   ├─→ vehicle.cip_status = 'clean'
   └─→ trip.state = 'finished'
   ↓
9. Vehicle Ready for Next Trip
```

### Time-Based Conditional Checks (Automated)

The system automatically monitors time elapsed:

- **< 24 hours:** Clean and available for dispatch
- **24-48 hours:** Requires sterilization before dispatch
- **> 48 hours:** Requires full CIP process

## 📋 Field Descriptions

### General Information
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| Vehicle No. | Related | Yes | Selected vehicle from Tanker Log |
| CIP Operator | Many2one | Yes | Employee who performed cleaning |

### CIP Information
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| Received From | Many2many | Auto | List of CCs from trip |
| DC No. | Char | Yes | Delivery Challan number |
| Dispatch Date | Date | Yes | Last dispatch date from CC |
| CIP Date & Time | Datetime | Yes | When CIP was performed |
| CIP Done By | Selection | Yes | Operator 1/2/3 |
| CIP Done With | Selection | Yes | Nitric Acid/Caustic Soda/Both |
| Chemical Residue | Selection | Yes | Negative/Positive |
| pH of Flash Water | Float | Yes | pH level (0-14) |
| Physical Check | Selection | Yes | OK/NOT OK |
| Analyst | Many2one | Yes | CIP Analyst employee |
| Is CIP Checked | Boolean | Yes | Confirmation checkbox |

## 🎯 Usage Examples

### Create a CIP Record

**Method 1: From Menu**
```
Milk Receipt → CIP Management → CIP Records → Create
```

**Method 2: From Vehicle**
```
Fleet → Vehicles → [Select Tanker] → Click "Create CIP" button
```

**Method 3: From Awaiting List**
```
Milk Receipt → CIP Management → Awaiting CIP List → [Select Vehicle] → Create CIP
```

### Complete CIP Process

```python
# Step 1: Fill Required Fields
- Vehicle No.: [Auto-selected or choose from dropdown]
- DC No.: Enter delivery challan number
- Dispatch Date: Select date
- CIP Done By: Select operator
- CIP Done With: Select chemical
- Chemical Residue: Negative
- pH of Flash Water: 7.0 (example)
- Physical Check: OK
- Analyst: Select analyst
- Is CIP Checked: ✓

# Step 2: Click "Start CIP" button

# Step 3: Complete cleaning

# Step 4: Click "Confirm Completion"
```

### View CIP Status

```
Fleet → Vehicles → [Filter: Tankers Only]
```

Vehicle list shows:
- 🟢 Clean (< 24 hrs)
- 🟡 Needs Sterilization (24-48 hrs)
- 🔴 Needs Full CIP (> 48 hrs)
- ⚫ Unknown (no CIP history)

## 🔧 Configuration

### Modify Time Thresholds

Edit `models/fleet_cip.py` → `_cron_check_cip_time()` method:

```python
if time_since_cip > 48:  # Change this value
    # Requires full CIP
elif time_since_cip > 24:  # Change this value
    # Requires sterilization
```

### Adjust Cron Frequency

```
Settings → Technical → Automation → Scheduled Actions
→ "Fleet CIP: Check CIP Time Status"
→ Change Interval (currently: 6 hours)
```

## 🛡️ Security & Access Rights

| User Group | Read | Write | Create | Delete |
|------------|------|-------|--------|--------|
| Fleet User | ✓ | ✓ | ✓ | ✗ |
| Fleet Manager | ✓ | ✓ | ✓ | ✓ |
| Public | ✓ | ✗ | ✗ | ✗ |

## 🔍 Troubleshooting

### CIP Records Not Showing
1. Check module is upgraded
2. Clear browser cache
3. Verify access rights

### Vehicle Not in "Awaiting CIP" List
- Ensure unloading is completed
- Check vehicle.state = 'awaiting_cip'
- Verify vehicle.fleet_body_type = 'tanker'

### Cannot Complete CIP
Ensure:
- ✓ Chemical Residue = "Negative"
- ✓ Physical Check = "OK"
- ✓ "Is CIP Checked" is checked
- ✓ All mandatory fields filled

### Cron Not Running
```
Settings → Technical → Scheduled Actions
→ "Fleet CIP: Check CIP Time Status"
→ Verify "Active" is checked
```

## 📊 Reports & Analytics

### Available Views

1. **CIP Records List**
   - All CIP records with filters
   - Group by vehicle, operator, status, date
   - Export capability

2. **Awaiting CIP Dashboard**
   - Real-time list of vehicles needing CIP
   - Quick create access
   - Filterable by location

3. **Vehicle CIP History**
   - View from vehicle record
   - Complete CIP timeline
   - Status tracking

## 🔄 Workflow States

### CIP Record States
- **Draft:** Initial state, can edit all fields
- **In Progress:** CIP started, operator working
- **Completed:** CIP finished, vehicle ready
- **Cancelled:** CIP cancelled, can reset to draft

### Vehicle States (CIP Related)
- **awaiting_cip:** Needs cleaning
- **available:** Clean and ready for trip

### CIP Status (Auto-computed)
- **clean:** < 24 hours since last CIP
- **requires_sterilization:** 24-48 hours
- **requires_full_cip:** > 48 hours
- **unknown:** No CIP history

## 📞 Support

### Log Files
```bash
# View Odoo logs
sudo tail -f /var/log/odoo/odoo-server.log

# Check for CIP-related errors
sudo grep -i "cip" /var/log/odoo/odoo-server.log
```

### Common Issues

**Q: Can I customize CIP fields?**
A: Yes, modify `models/fleet_cip.py` and update views accordingly

**Q: How to export CIP data?**
A: Use Odoo's standard export: List View → Action → Export

**Q: Can I add custom reports?**
A: Yes, create report templates in future updates

## 🎉 Module Structure

```
milk_receipt/
├── models/
│   ├── fleet_cip.py              # CIP model
│   ├── fleet_vehicle_cip.py      # Vehicle extension
│   └── unloading.py              # Updated with CIP integration
├── views/
│   ├── fleet_cip_views.xml       # CIP views
│   ├── fleet_vehicle_cip_views.xml  # Vehicle CIP views
│   └── menu_items.xml            # Updated with CIP menus
├── data/
│   ├── cip_sequence.xml          # CIP sequence
│   └── cip_cron.xml             # Scheduled action
└── security/
    └── ir.model.access.csv       # Updated with CIP access rights
```

## ✨ Features Summary

- ✅ Complete CIP process management
- ✅ Automated time-based status tracking
- ✅ Seamless workflow integration
- ✅ Quality control enforcement
- ✅ Mobile-friendly interface
- ✅ Comprehensive reporting
- ✅ Smart buttons for quick access
- ✅ Automated notifications
- ✅ Historical tracking
- ✅ Multi-user access control

---

**Module:** Milk Receipt  
**Version:** 18.0.0.0.5  
**CIP Integration:** Completed 2025-10-22  
**Author:** BRAC Dairy IT Team
