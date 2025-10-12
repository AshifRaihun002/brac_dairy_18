# Quality Control Module for Milk Receipt

This module extends the Milk Receipt functionality to include comprehensive quality control checks for incoming milk tankers.

## Features

1. **Quality Control Workflow**
   - Tanker entry with QC status tracking
   - Multi-compartment quality checks
   - Property and adulteration testing
   - Automated SNF calculation
   - QC approval/rejection workflow

2. **Key Functionality**
   - Record FAT, SNF, CLR, MBRT, and other quality parameters
   - Temperature and quantity recording
   - Seal verification
   - QC technician assignment and tracking
   - Rejection handling with reason tracking

3. **User Interface**
   - Dedicated QC tab in Tanker Entry form
   - Status tracking with visual indicators
   - Easy data entry with validation
   - Responsive design for mobile and desktop

## Installation

1. Install the module using the Odoo Apps interface or via command line:
   ```bash
   python odoo-bin -d your_database -i milk_receipt --stop-after-init
   ```

2. Assign appropriate access rights to users:
   - Quality Control group for QC technicians
   - Dairy Manager for oversight and overrides

## Usage

1. **Starting QC**
   - Open a Tanker Entry in 'Awaiting QC' state
   - Click 'Start QC' to begin quality checks
   - The system will create QC lines for each compartment

2. **Recording QC Data**
   - Enter test results for each compartment
   - Required fields: Temperature, Quantity, FAT, CLR, MBRT, etc.
   - SNF is automatically calculated
   - Mark alcohol test results

3. **Completing QC**
   - Click 'Complete QC' when all checks are done
   - The system will validate all required fields
   - Tanker status updates based on QC results

4. **Handling Rejections**
   - Click 'Reject' to flag quality issues
   - Provide a reason for rejection
   - The system will update the tanker status accordingly

## Technical Details

### Models
- `quality.check.custom.line`: Stores QC data for each compartment
- `tanker.entry.in`: Extended with QC fields and methods
- `qc.rejection.wizard`: Handles rejection workflow

### Security
- Dedicated 'Quality Control' security group
- Granular access controls for different user roles
- Field-level security for sensitive data

### Dependencies
- Odoo 18.0+
- milk_receipt module
- fleet_trip module

## Configuration

1. **Quality Parameters**
   - Configure acceptable ranges for FAT, SNF, etc. in the model
   - Update validation rules as per your quality standards

2. **User Groups**
   - Assign users to 'Quality Control' group for QC access
   - Configure additional security groups as needed

## Troubleshooting

- **Missing Compartments**: Ensure the vehicle has compartments configured
- **Validation Errors**: Check that all required fields are filled
- **Access Issues**: Verify user group assignments and access rights

## Support

For support, please contact your system administrator or open an issue in the repository.
