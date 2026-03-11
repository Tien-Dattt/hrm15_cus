#!/bin/bash
# Script bash đơn giản để load demo data

# Kiểm tra tham số
if [ $# -eq 0 ]; then
    echo "❌ Thiếu tên database!"
    echo "Cách sử dụng: ./load_demo.sh <database_name>"
    echo "Ví dụ: ./load_demo.sh my_odoo_db"
    exit 1
fi

DB_NAME=$1
echo "🚀 Bắt đầu load demo data vào database: $DB_NAME"

# Kiểm tra Odoo có sẵn không
if ! command -v odoo &> /dev/null; then
    echo "❌ Lỗi: Không tìm thấy lệnh 'odoo'"
    echo "💡 Hãy đảm bảo Odoo đã được cài đặt và có trong PATH"
    exit 1
fi

# Kiểm tra database tồn tại
if ! psql -lqt | cut -d \| -f 1 | grep -qw $DB_NAME; then
    echo "❌ Lỗi: Database '$DB_NAME' không tồn tại"
    echo "💡 Tạo database mới:"
    echo "   createdb -O odoo $DB_NAME"
    exit 1
fi

echo "📋 Kiểm tra module leave_management..."

# Kiểm tra module đã cài chưa
MODULE_CHECK=$(odoo -d $DB_NAME --list-modules 2>/dev/null | grep leave_management || echo "not_found")

if [[ $MODULE_CHECK == "not_found" ]]; then
    echo "⚠️  Module leave_management chưa được cài đặt"
    echo "🔧 Đang cài đặt module với demo data..."
    
    odoo -d $DB_NAME -i leave_management --load-language=vi_VN --stop-after-init
    
    if [ $? -eq 0 ]; then
        echo "✅ Module đã được cài đặt thành công với demo data!"
    else
        echo "❌ Lỗi khi cài đặt module"
        exit 1
    fi
else
    echo "✅ Module leave_management đã được cài đặt"
    echo "🔄 Đang update module với demo data..."
    
    odoo -d $DB_NAME -u leave_management --load-language=vi_VN --stop-after-init
    
    if [ $? -eq 0 ]; then
        echo "✅ Module đã được update thành công với demo data!"
    else
        echo "❌ Lỗi khi update module"
        exit 1
    fi
fi

echo ""
echo "🎉 HOÀN THÀNH! Demo data đã được load thành công"
echo ""
echo "📋 Kiểm tra kết quả trong Odoo:"
echo "   👥 Users: Settings > Users & Companies > Users"
echo "   👨‍💼 Employees: Employees > Employees"
echo "   📝 Leave Types: Time Off > Configuration > Time Off Types"
echo "   📊 Allocations: Time Off > My Time Off > Allocations"
echo "   📋 Sample Leaves: Time Off > My Time Off > My Time Off"
echo ""
echo "🔐 Demo users để test:"
echo "   - demo.employee / demo.employee (Employee)"
echo "   - demo.hr / demo.hr (HR User)"
echo "   - demo.hrmanager / demo.hrmanager (HR Manager)"
echo "   - demo.manager / demo.manager (Manager)"
echo "   - demo.sales / demo.sales (Sales)"
echo ""
echo "🚀 Khởi động Odoo server:"
echo "   odoo -d $DB_NAME"