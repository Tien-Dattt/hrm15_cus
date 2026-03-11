#!/bin/bash
# Script tự động phát hiện cách cài đặt Odoo và load demo data

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🔍 ODOO DEMO DATA LOADER - AUTO DETECTION${NC}"
echo "=================================================="

# Kiểm tra tham số
if [ $# -eq 0 ]; then
    echo -e "${RED}❌ Thiếu tên database!${NC}"
    echo "Cách sử dụng: $0 <database_name> [addons_path]"
    echo "Ví dụ: $0 my_odoo_db"
    echo "Ví dụ: $0 my_odoo_db ~/Odoo15_core/customs"
    exit 1
fi

DB_NAME=$1
CUSTOM_ADDONS_PATH=$2

echo -e "${YELLOW}📋 Target database: $DB_NAME${NC}"

# Phát hiện cách cài đặt Odoo
echo -e "${BLUE}🔍 Đang phát hiện cách cài đặt Odoo...${NC}"

ODOO_CMD=""
ADDONS_PATH=""

# Kiểm tra lệnh odoo
if command -v odoo &> /dev/null; then
    echo -e "${GREEN}✅ Tìm thấy lệnh 'odoo' trong PATH${NC}"
    ODOO_CMD="odoo"
    
# Kiểm tra lệnh odoo-bin
elif command -v odoo-bin &> /dev/null; then
    echo -e "${GREEN}✅ Tìm thấy lệnh 'odoo-bin' trong PATH${NC}"
    ODOO_CMD="odoo-bin"
    
# Kiểm tra Odoo15_core trong home directory
elif [ -f ~/Odoo15_core/odoo-bin ]; then
    echo -e "${GREEN}✅ Tìm thấy Odoo source tại ~/Odoo15_core/${NC}"
    ODOO_CMD="python3 ~/Odoo15_core/odoo-bin"
    ADDONS_PATH="~/Odoo15_core/addons"
    
    # Tìm customs directory
    if [ -d ~/Odoo15_core/customs ]; then
        ADDONS_PATH="$ADDONS_PATH,~/Odoo15_core/customs"
        echo -e "${GREEN}✅ Tìm thấy customs directory tại ~/Odoo15_core/customs${NC}"
    fi
    
# Kiểm tra các đường dẫn Odoo phổ biến khác
elif [ -f /opt/odoo/odoo-bin ]; then
    echo -e "${GREEN}✅ Tìm thấy Odoo tại /opt/odoo/${NC}"
    ODOO_CMD="python3 /opt/odoo/odoo-bin"
    ADDONS_PATH="/opt/odoo/addons"
    
elif [ -f ./odoo-bin ]; then
    echo -e "${GREEN}✅ Tìm thấy Odoo trong thư mục hiện tại${NC}"
    ODOO_CMD="python3 ./odoo-bin"
    ADDONS_PATH="./addons"
    
# Kiểm tra Python module
elif python3 -c "import odoo" &> /dev/null; then
    echo -e "${GREEN}✅ Tìm thấy Odoo Python module${NC}"
    ODOO_CMD="python3 -m odoo"
    
else
    echo -e "${RED}❌ Không tìm thấy Odoo!${NC}"
    echo -e "${YELLOW}💡 Các cách cài đặt Odoo:${NC}"
    echo "   1. Từ source: git clone https://github.com/odoo/odoo.git"
    echo "   2. Từ pip: pip3 install odoo"
    echo "   3. Từ package: sudo apt install odoo"
    echo "   4. Download từ odoo.com"
    exit 1
fi

# Sử dụng custom addons path nếu được cung cấp
if [ -n "$CUSTOM_ADDONS_PATH" ]; then
    if [ -n "$ADDONS_PATH" ]; then
        ADDONS_PATH="$ADDONS_PATH,$CUSTOM_ADDONS_PATH"
    else
        ADDONS_PATH="$CUSTOM_ADDONS_PATH"
    fi
    echo -e "${GREEN}✅ Sử dụng custom addons path: $CUSTOM_ADDONS_PATH${NC}"
fi

echo -e "${BLUE}🚀 Sử dụng lệnh: $ODOO_CMD${NC}"
if [ -n "$ADDONS_PATH" ]; then
    echo -e "${BLUE}📁 Addons path: $ADDONS_PATH${NC}"
fi

# Kiểm tra database tồn tại
echo -e "${BLUE}🔍 Kiểm tra database...${NC}"
if ! psql -lqt | cut -d \| -f 1 | grep -qw $DB_NAME; then
    echo -e "${YELLOW}⚠️  Database '$DB_NAME' không tồn tại${NC}"
    echo -e "${BLUE}🔧 Đang tạo database mới...${NC}"
    
    createdb -O odoo $DB_NAME
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ Database đã được tạo thành công!${NC}"
    else
        echo -e "${RED}❌ Lỗi khi tạo database${NC}"
        exit 1
    fi
else
    echo -e "${GREEN}✅ Database '$DB_NAME' đã tồn tại${NC}"
fi

# Xây dựng lệnh Odoo
ODOO_FULL_CMD="$ODOO_CMD -d $DB_NAME"
if [ -n "$ADDONS_PATH" ]; then
    ODOO_FULL_CMD="$ODOO_FULL_CMD --addons-path=$ADDONS_PATH"
fi

# Kiểm tra module leave_management
echo -e "${BLUE}🔍 Kiểm tra module leave_management...${NC}"

# Thử list modules để kiểm tra
MODULE_CHECK_CMD="$ODOO_FULL_CMD --list-modules --stop-after-init"
echo -e "${YELLOW}🔧 Chạy: $MODULE_CHECK_CMD${NC}"

if $MODULE_CHECK_CMD 2>/dev/null | grep -q "leave_management"; then
    echo -e "${GREEN}✅ Module leave_management đã được tìm thấy${NC}"
    
    # Kiểm tra module đã cài chưa
    INSTALLED_CHECK_CMD="$ODOO_FULL_CMD --list-installed --stop-after-init"
    if $INSTALLED_CHECK_CMD 2>/dev/null | grep -q "leave_management"; then
        echo -e "${GREEN}✅ Module đã được cài đặt, đang update với demo data...${NC}"
        UPDATE_CMD="$ODOO_FULL_CMD -u leave_management --load-language=vi_VN --stop-after-init"
        echo -e "${YELLOW}🔧 Chạy: $UPDATE_CMD${NC}"
        $UPDATE_CMD
    else
        echo -e "${YELLOW}⚠️  Module chưa được cài đặt, đang cài đặt với demo data...${NC}"
        INSTALL_CMD="$ODOO_FULL_CMD -i leave_management --load-language=vi_VN --stop-after-init"
        echo -e "${YELLOW}🔧 Chạy: $INSTALL_CMD${NC}"
        $INSTALL_CMD
    fi
    
else
    echo -e "${RED}❌ Không tìm thấy module leave_management${NC}"
    echo -e "${YELLOW}💡 Kiểm tra:${NC}"
    echo "   - Module có trong addons path không?"
    echo "   - Đường dẫn addons có đúng không?"
    echo "   - File __manifest__.py có tồn tại không?"
    
    if [ -n "$ADDONS_PATH" ]; then
        echo -e "${BLUE}🔍 Kiểm tra đường dẫn addons:${NC}"
        IFS=',' read -ra PATHS <<< "$ADDONS_PATH"
        for path in "${PATHS[@]}"; do
            expanded_path=$(eval echo $path)  # Expand ~ and variables
            echo "   - $expanded_path"
            if [ -d "$expanded_path/leave_management" ]; then
                echo -e "${GREEN}     ✅ Tìm thấy leave_management${NC}"
            else
                echo -e "${RED}     ❌ Không tìm thấy leave_management${NC}"
            fi
        done
    fi
    exit 1
fi

# Kiểm tra kết quả
if [ $? -eq 0 ]; then
    echo ""
    echo -e "${GREEN}🎉 HOÀN THÀNH! Demo data đã được load thành công${NC}"
    echo ""
    echo -e "${BLUE}📋 Kiểm tra kết quả trong Odoo:${NC}"
    echo "   👥 Users: Settings > Users & Companies > Users"
    echo "   👨‍💼 Employees: Employees > Employees"
    echo "   📝 Leave Types: Time Off > Configuration > Time Off Types"
    echo "   📊 Allocations: Time Off > My Time Off > Allocations"
    echo "   📋 Sample Leaves: Time Off > My Time Off > My Time Off"
    echo ""
    echo -e "${BLUE}🔐 Demo users để test:${NC}"
    echo "   - demo.employee / demo.employee (Employee)"
    echo "   - demo.hr / demo.hr (HR User)"
    echo "   - demo.hrmanager / demo.hrmanager (HR Manager)"
    echo "   - demo.manager / demo.manager (Manager)"
    echo "   - demo.sales / demo.sales (Sales)"
    echo ""
    echo -e "${BLUE}🚀 Khởi động Odoo server:${NC}"
    echo "   $ODOO_FULL_CMD"
    
else
    echo -e "${RED}❌ Có lỗi xảy ra khi load demo data${NC}"
    exit 1
fi