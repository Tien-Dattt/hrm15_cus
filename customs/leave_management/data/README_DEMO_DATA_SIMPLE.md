# HƯỚNG DẪN SỬ DỤNG DỮ LIỆU MẪU ĐƠN GIẢN

## Tổng quan
Dữ liệu mẫu đơn giản được thiết kế để tương thích với mọi cấu hình Odoo 15, không phụ thuộc vào company cụ thể và chỉ sử dụng các fields cơ bản.

## Cấu trúc dữ liệu

### 1. Departments (3 phòng ban)
- **Phòng Công nghệ thông tin** (IT)
- **Phòng Nhân sự** (HR) 
- **Phòng Kinh doanh** (Sales)

### 2. Users & Employees (5 người)
| Tên | Login | Email | Role | Department |
|-----|-------|-------|------|------------|
| Nguyễn Văn An | demo.employee | employee@demo.com | Employee | IT |
| Trần Thị Bình | demo.hr | hr@demo.com | HR User | HR |
| Lê Văn Cường | demo.hrmanager | hrmanager@demo.com | HR Manager | HR |
| Phạm Thị Dung | demo.manager | manager@demo.com | Manager | IT |
| Hoàng Văn Em | demo.sales | sales@demo.com | Employee | Sales |

### 3. Leave Types (5 loại)
- **Nghỉ phép năm** - Cần phân bổ, duyệt 2 cấp
- **Nghỉ ốm** - Cần phân bổ, chỉ HR duyệt, yêu cầu đính kèm
- **Nghỉ việc riêng** - Cần phân bổ, duyệt 2 cấp, 50% lương
- **Nghỉ thai sản** - Cần phân bổ, chỉ HR duyệt, yêu cầu đính kèm
- **Nghỉ không lương** - Không cần phân bổ, duyệt 2 cấp

### 4. Allocations (Phân bổ)
- Nghỉ phép năm: 12-18 ngày/người
- Nghỉ ốm: 30 ngày/người
- Nghỉ việc riêng: 5 ngày/người
- Nghỉ thai sản: 180 ngày (chỉ nhân viên nữ)

### 5. Sample Leaves (10 đơn nghỉ)
- Các trạng thái khác nhau: Draft, Confirmed, Approved, Refused
- Các loại nghỉ khác nhau
- Thời gian trong quá khứ, hiện tại và tương lai

## Cách load dữ liệu

### Phương pháp 1: Tự động (khi cài module)
Dữ liệu sẽ được load tự động khi cài đặt module với demo data:
```bash
# Cài module với demo data
odoo -d your_database -i leave_management --load-language=vi_VN
```

### Phương pháp 2: Manual load
Sử dụng script an toàn:
```bash
# Chạy script load dữ liệu
python3 customs/leave_management/scripts/load_demo_data_safe.py your_database
```

### Phương pháp 3: Odoo shell
```python
# Trong Odoo shell
env['ir.model.data'].load_data('leave_management', 'data/demo_data_simple.xml')
env['ir.model.data'].load_data('leave_management', 'data/demo_leave_types_simple.xml')
env['ir.model.data'].load_data('leave_management', 'data/demo_allocations_simple.xml')
env['ir.model.data'].load_data('leave_management', 'data/demo_leaves_simple.xml')
```

## Kiểm tra sau khi load

### 1. Kiểm tra Departments
```
Settings > Users & Companies > Departments
```
Phải thấy 3 phòng ban mới

### 2. Kiểm tra Users
```
Settings > Users & Companies > Users
```
Phải thấy 5 users mới với login demo.*

### 3. Kiểm tra Employees
```
Employees > Employees
```
Phải thấy 5 employees mới

### 4. Kiểm tra Leave Types
```
Time Off > Configuration > Time Off Types
```
Phải thấy 5 leave types mới

### 5. Kiểm tra Allocations
```
Time Off > My Time Off > Allocations
```
Phải thấy các allocations đã được tạo

### 6. Kiểm tra Leaves
```
Time Off > My Time Off > My Time Off
```
Phải thấy 10 đơn nghỉ mẫu

## Troubleshooting

### Lỗi: Field không tồn tại
Nếu gặp lỗi về custom fields, có thể:
1. Module chưa được cài đặt đúng
2. Database chưa được update
3. Chạy lệnh update:
```bash
odoo -d your_database -u leave_management
```

### Lỗi: Company reference
Nếu gặp lỗi về company, dữ liệu sẽ sử dụng company mặc định của hệ thống.

### Lỗi: Permission denied
Đảm bảo user có quyền:
- Administration/Settings
- Human Resources/Administrator

## Tùy chỉnh dữ liệu

### Thay đổi thông tin cơ bản
Chỉnh sửa các file XML:
- `demo_data_simple.xml` - Users, employees, departments
- `demo_leave_types_simple.xml` - Leave types
- `demo_allocations_simple.xml` - Allocations
- `demo_leaves_simple.xml` - Sample leaves

### Thêm dữ liệu mới
Tạo file XML mới và thêm vào manifest.py

## Lưu ý quan trọng

1. **Backup database** trước khi load demo data
2. **Kiểm tra permissions** của user hiện tại
3. **Test trên database development** trước
4. Dữ liệu demo chỉ nên dùng cho **testing/training**
5. **Không sử dụng** trên production database

## Liên hệ hỗ trợ
Nếu gặp vấn đề, vui lòng kiểm tra:
1. Log files của Odoo
2. Module đã được cài đặt đúng chưa
3. Database có đủ quyền không
4. Custom fields đã được tạo chưa