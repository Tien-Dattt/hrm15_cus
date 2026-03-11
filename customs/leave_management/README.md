# Student Leave Management System

Module quản lý nghỉ phép nâng cao cho Odoo 15.0 Enterprise Edition.

## Tổng quan

Module này mở rộng chức năng quản lý nghỉ phép cơ bản của Odoo (`hr_holidays`) với các tính năng bổ sung:

- ✅ Chọn giờ tùy chỉnh cho nghỉ phép nhiều ngày
- ✅ Theo dõi địa điểm nghỉ phép
- ✅ Đính kèm tài liệu cho đơn xin nghỉ
- ✅ Lịch sử số dư nghỉ phép chi tiết
- ✅ Điều chỉnh đơn đã duyệt (chỉ HR Manager)
- ✅ Báo cáo nâng cao
- ✅ Tự động tính toán số dư

## Yêu cầu hệ thống

- Odoo 15.0 Enterprise Edition
- Python 3.8+
- PostgreSQL 12+
- Các module phụ thuộc:
  - `hr` - Quản lý nhân sự
  - `hr_holidays` - Quản lý nghỉ phép cơ bản
  - `calendar` - Lịch làm việc
  - `resource` - Quản lý tài nguyên
  - `mail` - Hệ thống email

## Cài đặt

### 1. Copy module vào addons path

```bash
# Copy module vào thư mục addons
cp -r student_leave_management /path/to/odoo/addons/

# Hoặc thêm đường dẫn vào addons_path trong config file
# addons_path = /path/to/odoo/addons,/path/to/student_leave_management
```

### 2. Cập nhật danh sách module

```bash
# Khởi động lại Odoo với tham số update apps list
python3 odoo-bin -c /path/to/config.conf --update=all
```

### 3. Cài đặt module

Có 2 cách cài đặt:

**Cách 1: Qua giao diện web**
1. Đăng nhập Odoo với quyền Administrator
2. Vào Apps menu
3. Xóa filter "Apps" để hiển thị tất cả modules
4. Tìm kiếm "Student Leave Management System"
5. Click Install

**Cách 2: Qua command line**
```bash
python3 odoo-bin -c /path/to/config.conf -d database_name -i student_leave_management
```

## Cấu trúc module

```
student_leave_management/
├── __init__.py                 # Module initialization
├── __manifest__.py             # Module metadata
├── README.md                   # Tài liệu này
│
├── models/                     # Business logic
│   ├── __init__.py
│   ├── hr_leave.py            # Model nghỉ phép (extend)
│   ├── hr_leave_type.py       # Loại nghỉ phép (extend)
│   ├── hr_leave_allocation.py # Phân bổ nghỉ phép (extend)
│   ├── hr_employee.py         # Nhân viên (extend)
│   └── hr_leave_balance_history.py  # Lịch sử số dư
│
├── views/                      # XML views
│   ├── hr_leave_views.xml
│   ├── hr_leave_type_views.xml
│   ├── hr_leave_allocation_views.xml
│   ├── hr_employee_views.xml
│   ├── hr_leave_balance_history_views.xml
│   └── menu_views.xml
│
├── wizards/                    # Transient models
│   ├── __init__.py
│   ├── hr_leave_adjust_wizard.py
│   ├── hr_leave_adjust_wizard_views.xml
│   ├── hr_leave_report_wizard.py
│   └── hr_leave_report_wizard_views.xml
│
├── reports/                    # Reports
│   ├── __init__.py
│   ├── hr_leave_report.py
│   └── hr_leave_report_templates.xml
│
├── security/                   # Access rights
│   ├── ir.model.access.csv
│   └── hr_leave_security.xml
│
├── data/                       # Default data
│   ├── hr_leave_type_data.xml
│   ├── mail_template_data.xml
│   └── ir_cron_data.xml
│
├── tests/                      # Unit tests
│   ├── __init__.py
│   ├── test_hr_leave.py
│   ├── test_hr_leave_allocation.py
│   ├── test_hr_leave_balance_history.py
│   ├── test_hr_leave_workflow.py
│   ├── test_hr_leave_adjust_wizard.py
│   ├── test_hr_leave_security.py
│   └── test_hr_leave_performance.py
│
└── static/                     # Frontend assets
    └── src/
```

## Tính năng chính

### 1. Quản lý đơn nghỉ phép

**Tạo đơn nghỉ phép:**
- Chọn loại nghỉ phép
- Chọn ngày bắt đầu/kết thúc
- Chọn giờ cụ thể (cho nghỉ nhiều ngày)
- Nhập lý do nghỉ
- Chọn địa điểm nghỉ (nếu có)
- Đính kèm tài liệu (giấy tờ y tế, v.v.)

**Workflow phê duyệt:**
```
Draft → Submitted → Approved → Validated
                  ↓
                Refused
```

### 2. Phân bổ nghỉ phép

- Tự động phân bổ theo chu kỳ (hàng tháng/năm)
- Phân bổ thủ công bởi HR Manager
- Theo dõi số dư còn lại
- Lịch sử thay đổi số dư

### 3. Điều chỉnh đơn đã duyệt

HR Manager có thể điều chỉnh:
- Ngày bắt đầu/kết thúc
- Số ngày nghỉ
- Loại nghỉ phép
- Lý do điều chỉnh (bắt buộc)

### 4. Báo cáo

- Báo cáo tổng hợp theo nhân viên
- Báo cáo theo loại nghỉ phép
- Báo cáo theo phòng ban
- Báo cáo theo khoảng thời gian
- Export PDF/Excel

### 5. Lịch sử số dư

Tự động ghi lại mọi thay đổi:
- Phân bổ mới
- Sử dụng nghỉ phép
- Điều chỉnh số dư
- Hết hạn nghỉ phép

## Chạy Tests

Module có 7 test suites với 57 test cases.

### Chạy tất cả tests

```bash
# Chạy tất cả tests của module
python3 odoo-bin -c /path/to/config.conf -d test_database --test-enable --stop-after-init -i student_leave_management

# Chạy tests và log chi tiết
python3 odoo-bin -c /path/to/config.conf -d test_database --test-enable --log-level=test --stop-after-init -i student_leave_management
```

### Chạy test suite cụ thể

```bash
# Chỉ chạy test cho model hr.leave
python3 odoo-bin -c /path/to/config.conf -d test_database --test-enable --test-tags=student_leave_management.test_hr_leave --stop-after-init

# Chạy test workflow
python3 odoo-bin -c /path/to/config.conf -d test_database --test-enable --test-tags=student_leave_management.test_hr_leave_workflow --stop-after-init

# Chạy test security
python3 odoo-bin -c /path/to/config.conf -d test_database --test-enable --test-tags=student_leave_management.test_hr_leave_security --stop-after-init
```

### Danh sách Test Suites

| Test Suite | Số Tests | Mô tả |
|-----------|----------|-------|
| `test_hr_leave.py` | 10 | Test model hr.leave cơ bản |
| `test_hr_leave_allocation.py` | 6 | Test phân bổ nghỉ phép |
| `test_hr_leave_balance_history.py` | 8 | Test lịch sử số dư |
| `test_hr_leave_workflow.py` | 8 | Test workflow phê duyệt |
| `test_hr_leave_adjust_wizard.py` | 9 | Test wizard điều chỉnh |
| `test_hr_leave_security.py` | 9 | Test phân quyền |
| `test_hr_leave_performance.py` | 7 | Test hiệu năng |
| **Tổng** | **57** | |

### Test Coverage

Các test cases cover:
- ✅ CRUD operations
- ✅ Business logic validation
- ✅ Workflow transitions
- ✅ Security rules
- ✅ Computed fields
- ✅ Constraints
- ✅ Performance (bulk operations)
- ✅ Edge cases

## Sử dụng

### Cho nhân viên

1. **Tạo đơn xin nghỉ:**
   - Vào menu: Time Off → My Time Off → New
   - Điền thông tin đơn nghỉ
   - Click "Submit to Manager"

2. **Xem số dư:**
   - Vào menu: Time Off → My Time Off
   - Xem dashboard hiển thị số dư các loại nghỉ phép

3. **Xem lịch sử:**
   - Vào menu: Time Off → My Time Off → Balance History
   - Xem chi tiết mọi thay đổi số dư

### Cho Manager

1. **Phê duyệt đơn:**
   - Vào menu: Time Off → Manager → Time Off to Approve
   - Review đơn nghỉ
   - Click "Approve" hoặc "Refuse"

2. **Xem đơn của team:**
   - Vào menu: Time Off → Manager → Team Time Off
   - Xem tất cả đơn của nhân viên trong team

### Cho HR Manager

1. **Phân bổ nghỉ phép:**
   - Vào menu: Time Off → Configuration → Allocations
   - Click "New"
   - Chọn nhân viên, loại nghỉ phép, số ngày
   - Click "Approve"

2. **Điều chỉnh đơn đã duyệt:**
   - Mở đơn nghỉ đã duyệt
   - Click "Adjust Leave"
   - Nhập thông tin điều chỉnh
   - Click "Adjust"

3. **Xem báo cáo:**
   - Vào menu: Time Off → Reporting
   - Chọn loại báo cáo
   - Chọn filters
   - Click "Generate Report"

4. **Quản lý loại nghỉ phép:**
   - Vào menu: Time Off → Configuration → Time Off Types
   - Tạo/sửa loại nghỉ phép
   - Cấu hình validation rules

## Phân quyền

Module định nghĩa 3 nhóm quyền:

### 1. Time Off User (Nhân viên)
- Tạo đơn nghỉ của mình
- Xem đơn nghỉ của mình
- Xem số dư của mình
- Xem lịch sử số dư của mình

### 2. Time Off Manager (Quản lý)
- Tất cả quyền của User
- Phê duyệt đơn nghỉ của team
- Xem đơn nghỉ của team
- Xem báo cáo team

### 3. Time Off Administrator (HR Manager)
- Tất cả quyền của Manager
- Phân bổ nghỉ phép
- Điều chỉnh đơn đã duyệt
- Quản lý loại nghỉ phép
- Xem tất cả báo cáo
- Cấu hình hệ thống

## Cấu hình

### 1. Loại nghỉ phép

Vào: Time Off → Configuration → Time Off Types

Cấu hình:
- Tên loại nghỉ phép
- Màu sắc hiển thị
- Yêu cầu phê duyệt (Yes/No)
- Số người phê duyệt
- Cho phép âm số dư (Yes/No)
- Đơn vị tính (Days/Hours)
- Validation rules

### 2. Scheduled Actions

Module tự động chạy các scheduled actions:

**Update Leave Balance History (Hàng ngày 00:00)**
- Cập nhật lịch sử số dư
- Tính toán số dư hiện tại
- Ghi log thay đổi

Vào: Settings → Technical → Automation → Scheduled Actions

### 3. Email Templates

Module có sẵn email templates:

- Leave Request Submitted
- Leave Request Approved
- Leave Request Refused
- Leave Adjusted Notification

Vào: Settings → Technical → Email → Templates

## Troubleshooting

### Lỗi: Module không xuất hiện trong Apps

**Giải pháp:**
```bash
# Update apps list
python3 odoo-bin -c config.conf -d database_name --update=all

# Hoặc xóa filter "Apps" trong Apps menu
```

### Lỗi: Tests failed

**Giải pháp:**
```bash
# Chạy tests với log chi tiết
python3 odoo-bin -c config.conf -d test_db --test-enable --log-level=test --stop-after-init -i student_leave_management

# Kiểm tra log file
tail -f /var/log/odoo/odoo.log
```

### Lỗi: Access denied

**Giải pháp:**
- Kiểm tra user có thuộc đúng group không
- Vào: Settings → Users & Companies → Users
- Edit user → Tab "Access Rights"
- Chọn đúng group: Time Off User/Manager/Administrator

### Lỗi: Số dư không đúng

**Giải pháp:**
```python
# Chạy recompute balance qua shell
python3 odoo-bin shell -c config.conf -d database_name

# Trong shell:
>>> employees = env['hr.employee'].search([])
>>> employees._compute_leave_balance()
>>> env.cr.commit()
```

## Development

### Coding Standards

Module tuân thủ:
- PEP8 Python coding style
- Odoo/OCA development guidelines
- No `cr.commit()` in code (except tests)
- Use ORM methods, avoid raw SQL
- Proper security (access rights + record rules)
- Comprehensive docstrings
- Unit tests for all features

### Extending the module

**Thêm field mới:**

```python
# models/hr_leave.py
class HrLeave(models.Model):
    _inherit = 'hr.leave'
    
    custom_field = fields.Char('Custom Field')
```

**Thêm view:**

```xml
<!-- views/hr_leave_views.xml -->
<record id="view_hr_leave_form_custom" model="ir.ui.view">
    <field name="name">hr.leave.form.custom</field>
    <field name="model">hr.leave</field>
    <field name="inherit_id" ref="student_leave_management.view_hr_leave_form"/>
    <field name="arch" type="xml">
        <field name="location" position="after">
            <field name="custom_field"/>
        </field>
    </field>
</record>
```

**Thêm test:**

```python
# tests/test_custom.py
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

@tagged('post_install', '-at_install', 'student_leave_management')
class TestCustom(TransactionCase):
    
    def test_custom_feature(self):
        # Test code here
        pass
```

## Changelog

### Version 15.0.1.0.0 (2024-03-10)
- Initial release
- Core leave management features
- Custom time selection
- Location tracking
- Attachment support
- Balance history
- Adjust wizard
- Enhanced reporting
- 57 unit tests

## License

LGPL-3 - GNU Lesser General Public License v3.0

Module này dựa trên Odoo Community Edition và tuân thủ LGPL-3 license.

## Tác giả

Student Developer - Thesis Project

## Hỗ trợ

Nếu gặp vấn đề hoặc có câu hỏi:
1. Kiểm tra phần Troubleshooting
2. Xem Odoo logs: `/var/log/odoo/odoo.log`
3. Chạy tests để verify module hoạt động đúng
4. Kiểm tra Odoo documentation: https://www.odoo.com/documentation/15.0/

## Tài liệu tham khảo

- [Odoo 15 Documentation](https://www.odoo.com/documentation/15.0/)
- [Odoo Development Guidelines](https://www.odoo.com/documentation/15.0/developer/reference/backend/guidelines.html)
- [OCA Guidelines](https://github.com/OCA/odoo-community.org/blob/master/website/Contribution/CONTRIBUTING.rst)
- Design Document: `leave_management_design**.md`
- System Design: `system_design_document*.md`
