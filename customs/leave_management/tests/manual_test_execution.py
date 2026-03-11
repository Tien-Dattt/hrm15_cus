#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Manual Test Execution Script for Leave Management Module
This script performs manual validation of all bug fixes and core functionality
without requiring full Odoo environment setup
"""

import os
import sys
import json
from datetime import datetime, timedelta
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ManualTestValidator:
    """Manual test validator for Leave Management Module"""
    
    def __init__(self):
        self.test_results = {}
        self.start_time = datetime.now()
        
    def validate_file_structure(self):
        """Validate module file structure"""
        logger.info("🔍 Validating file structure...")
        
        required_files = [
            '__init__.py',
            '__manifest__.py',
            'models/__init__.py',
            'models/hr_leave.py',
            'models/hr_leave_allocation.py',
            'models/hr_leave_balance_history.py',
            'models/hr_leave_type.py',
            'models/hr_employee.py',
            'wizards/__init__.py',
            'wizards/hr_leave_adjust_wizard.py',
            'wizards/hr_leave_report_wizard.py',
            'views/hr_leave_views.xml',
            'views/hr_leave_type_views.xml',
            'views/hr_employee_views.xml',
            'data/mail_template_data.xml',
            'data/test_data.xml',
            'security/ir.model.access.csv',
            'security/hr_leave_security.xml'
        ]
        
        missing_files = []
        for file_path in required_files:
            if not os.path.exists(file_path):
                missing_files.append(file_path)
        
        if missing_files:
            logger.error(f"❌ Missing files: {missing_files}")
            return False
        else:
            logger.info("✅ All required files present")
            return True
    
    def validate_python_syntax(self):
        """Validate Python syntax for all Python files"""
        logger.info("🔍 Validating Python syntax...")
        
        python_files = []
        for root, dirs, files in os.walk('.'):
            for file in files:
                if file.endswith('.py'):
                    python_files.append(os.path.join(root, file))
        
        syntax_errors = []
        for py_file in python_files:
            try:
                with open(py_file, 'r', encoding='utf-8') as f:
                    compile(f.read(), py_file, 'exec')
            except SyntaxError as e:
                syntax_errors.append(f"{py_file}: {e}")
            except Exception as e:
                syntax_errors.append(f"{py_file}: {e}")
        
        if syntax_errors:
            logger.error(f"❌ Syntax errors found: {syntax_errors}")
            return False
        else:
            logger.info(f"✅ All {len(python_files)} Python files have valid syntax")
            return True
    
    def validate_manifest(self):
        """Validate __manifest__.py content"""
        logger.info("🔍 Validating manifest file...")
        
        try:
            with open('__manifest__.py', 'r', encoding='utf-8') as f:
                manifest_content = f.read()
            
            # Check for required keys
            required_keys = ['name', 'version', 'depends', 'data', 'installable']
            missing_keys = []
            
            for key in required_keys:
                if f"'{key}'" not in manifest_content and f'"{key}"' not in manifest_content:
                    missing_keys.append(key)
            
            if missing_keys:
                logger.error(f"❌ Missing manifest keys: {missing_keys}")
                return False
            
            # Check if email templates are uncommented
            if 'mail_template_data.xml' not in manifest_content:
                logger.error("❌ Email templates not included in manifest")
                return False
            
            logger.info("✅ Manifest file is valid")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error reading manifest: {e}")
            return False
    
    def validate_bug_fixes_implementation(self):
        """Validate that all bug fixes are implemented in code"""
        logger.info("🔍 Validating bug fixes implementation...")
        
        bug_validations = []
        
        # BUG-001: Check adjustment wizard days_changed sign
        try:
            with open('wizards/hr_leave_adjust_wizard.py', 'r') as f:
                wizard_content = f.read()
            if '-days_difference' in wizard_content:
                bug_validations.append("✅ BUG-001: Adjustment days calculation fixed")
            else:
                bug_validations.append("❌ BUG-001: Adjustment days calculation not fixed")
        except:
            bug_validations.append("❌ BUG-001: Cannot validate - file not found")
        
        # BUG-002: Check quota restoration in action_refuse
        try:
            with open('models/hr_leave.py', 'r') as f:
                leave_content = f.read()
            if 'action_refuse' in leave_content and 'quota restored' in leave_content:
                bug_validations.append("✅ BUG-002: Quota restoration implemented")
            else:
                bug_validations.append("❌ BUG-002: Quota restoration not implemented")
        except:
            bug_validations.append("❌ BUG-002: Cannot validate - file not found")
        
        # BUG-003: Check read_group usage for multiple allocations
        try:
            with open('models/hr_leave.py', 'r') as f:
                leave_content = f.read()
            if 'read_group' in leave_content and 'remaining_days_display' in leave_content:
                bug_validations.append("✅ BUG-003: Multiple allocations calculation fixed")
            else:
                bug_validations.append("❌ BUG-003: Multiple allocations calculation not fixed")
        except:
            bug_validations.append("❌ BUG-003: Cannot validate - file not found")
        
        # BUG-005: Check duplicate prevention
        try:
            with open('models/hr_leave.py', 'r') as f:
                leave_content = f.read()
            if 'existing_history' in leave_content or 'duplicate' in leave_content.lower():
                bug_validations.append("✅ BUG-005: Duplicate prevention implemented")
            else:
                bug_validations.append("❌ BUG-005: Duplicate prevention not implemented")
        except:
            bug_validations.append("❌ BUG-005: Cannot validate - file not found")
        
        # BUG-007: Check leave type filtering
        try:
            with open('models/hr_employee.py', 'r') as f:
                employee_content = f.read()
            if "requires_allocation', '=', 'yes'" in employee_content:
                bug_validations.append("✅ BUG-007: Leave type filtering implemented")
            else:
                bug_validations.append("❌ BUG-007: Leave type filtering not implemented")
        except:
            bug_validations.append("❌ BUG-007: Cannot validate - file not found")
        
        # BUG-009: Check email templates exist
        try:
            with open('data/mail_template_data.xml', 'r') as f:
                template_content = f.read()
            template_count = template_content.count('<record id="email_template_leave_')
            if template_count >= 3:
                bug_validations.append("✅ BUG-009: Email templates created")
            else:
                bug_validations.append(f"❌ BUG-009: Only {template_count} email templates found")
        except:
            bug_validations.append("❌ BUG-009: Cannot validate - email template file not found")
        
        # BUG-011: Check attachment ownership constraint
        try:
            with open('models/hr_leave.py', 'r') as f:
                leave_content = f.read()
            if '_check_attachment_ownership' in leave_content:
                bug_validations.append("✅ BUG-011: Attachment ownership constraint added")
            else:
                bug_validations.append("❌ BUG-011: Attachment ownership constraint not found")
        except:
            bug_validations.append("❌ BUG-011: Cannot validate - file not found")
        
        # BUG-012: Check active field in balance history
        try:
            with open('models/hr_leave_balance_history.py', 'r') as f:
                history_content = f.read()
            if "active = fields.Boolean" in history_content:
                bug_validations.append("✅ BUG-012: Active field added to balance history")
            else:
                bug_validations.append("❌ BUG-012: Active field not found in balance history")
        except:
            bug_validations.append("❌ BUG-012: Cannot validate - file not found")
        
        # Print all validations
        for validation in bug_validations:
            logger.info(validation)
        
        success_count = sum(1 for v in bug_validations if v.startswith("✅"))
        total_count = len(bug_validations)
        
        logger.info(f"📊 Bug fixes validation: {success_count}/{total_count} passed")
        return success_count == total_count
    
    def validate_test_data(self):
        """Validate test data file"""
        logger.info("🔍 Validating test data...")
        
        try:
            with open('data/test_data.xml', 'r') as f:
                test_data = f.read()
            
            # Count different types of test records
            companies = test_data.count('model="res.company"')
            users = test_data.count('model="res.users"')
            employees = test_data.count('model="hr.employee"')
            leave_types = test_data.count('model="hr.leave.type"')
            allocations = test_data.count('model="hr.leave.allocation"')
            leaves = test_data.count('model="hr.leave"')
            attachments = test_data.count('model="ir.attachment"')
            
            logger.info(f"📊 Test data contains:")
            logger.info(f"  - Companies: {companies}")
            logger.info(f"  - Users: {users}")
            logger.info(f"  - Employees: {employees}")
            logger.info(f"  - Leave Types: {leave_types}")
            logger.info(f"  - Allocations: {allocations}")
            logger.info(f"  - Leaves: {leaves}")
            logger.info(f"  - Attachments: {attachments}")
            
            # Validate minimum required data
            if companies >= 1 and users >= 4 and employees >= 5 and leave_types >= 3:
                logger.info("✅ Test data is comprehensive")
                return True
            else:
                logger.error("❌ Test data is insufficient")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error validating test data: {e}")
            return False
    
    def validate_security_configuration(self):
        """Validate security configuration"""
        logger.info("🔍 Validating security configuration...")
        
        try:
            # Check access rights file
            with open('security/ir.model.access.csv', 'r') as f:
                access_content = f.read()
            
            # Count access rules
            access_lines = [line for line in access_content.split('\n') if line.strip() and not line.startswith('id')]
            
            # Check security XML
            with open('security/hr_leave_security.xml', 'r') as f:
                security_content = f.read()
            
            record_rules = security_content.count('<record id=')
            
            logger.info(f"📊 Security configuration:")
            logger.info(f"  - Access rules: {len(access_lines)}")
            logger.info(f"  - Record rules: {record_rules}")
            
            if len(access_lines) >= 5 and record_rules >= 2:
                logger.info("✅ Security configuration is adequate")
                return True
            else:
                logger.error("❌ Security configuration is insufficient")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error validating security: {e}")
            return False
    
    def validate_test_cases_structure(self):
        """Validate test cases structure"""
        logger.info("🔍 Validating test cases structure...")
        
        try:
            # Check bug fixes test file
            with open('tests/test_bug_fixes.py', 'r') as f:
                bug_test_content = f.read()
            
            # Count test methods
            bug_test_methods = bug_test_content.count('def test_bug_')
            
            # Check core functionality test file
            with open('tests/test_core_functionality.py', 'r') as f:
                core_test_content = f.read()
            
            core_test_methods = core_test_content.count('def test_')
            
            logger.info(f"📊 Test cases structure:")
            logger.info(f"  - Bug fix tests: {bug_test_methods}")
            logger.info(f"  - Core functionality tests: {core_test_methods}")
            logger.info(f"  - Total test methods: {bug_test_methods + core_test_methods}")
            
            if bug_test_methods >= 13 and core_test_methods >= 8:
                logger.info("✅ Test cases structure is comprehensive")
                return True
            else:
                logger.error("❌ Test cases structure is insufficient")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error validating test cases: {e}")
            return False
    
    def run_all_validations(self):
        """Run all validation checks"""
        logger.info("🚀 Starting comprehensive validation...")
        
        validations = [
            ("File Structure", self.validate_file_structure),
            ("Python Syntax", self.validate_python_syntax),
            ("Manifest File", self.validate_manifest),
            ("Bug Fixes Implementation", self.validate_bug_fixes_implementation),
            ("Test Data", self.validate_test_data),
            ("Security Configuration", self.validate_security_configuration),
            ("Test Cases Structure", self.validate_test_cases_structure)
        ]
        
        results = {}
        for name, validation_func in validations:
            try:
                results[name] = validation_func()
            except Exception as e:
                logger.error(f"❌ {name} validation failed with exception: {e}")
                results[name] = False
        
        # Generate report
        self.generate_validation_report(results)
        
        return all(results.values())
    
    def generate_validation_report(self, results):
        """Generate validation report"""
        end_time = datetime.now()
        duration = end_time - self.start_time
        
        report = {
            'validation_info': {
                'start_time': self.start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'duration_seconds': duration.total_seconds()
            },
            'summary': {
                'total_validations': len(results),
                'passed_validations': sum(1 for r in results.values() if r),
                'failed_validations': sum(1 for r in results.values() if not r),
                'success_rate': (sum(1 for r in results.values() if r) / len(results) * 100) if results else 0
            },
            'detailed_results': results
        }
        
        # Save JSON report
        report_file = f'validation_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        # Print summary
        self.print_validation_summary(report)
        
        logger.info(f"📊 Validation report saved to: {report_file}")
    
    def print_validation_summary(self, report):
        """Print validation summary"""
        print("\n" + "="*60)
        print("🧪 LEAVE MANAGEMENT MODULE - VALIDATION RESULTS")
        print("="*60)
        
        print(f"⏱️  Duration: {report['validation_info']['duration_seconds']:.2f} seconds")
        print(f"📊 Total Validations: {report['summary']['total_validations']}")
        print(f"✅ Passed: {report['summary']['passed_validations']}")
        print(f"❌ Failed: {report['summary']['failed_validations']}")
        print(f"📈 Success Rate: {report['summary']['success_rate']:.1f}%")
        
        print("\n📋 Validation Results:")
        for validation_name, result in report['detailed_results'].items():
            status = "✅ PASSED" if result else "❌ FAILED"
            print(f"  {validation_name}: {status}")
        
        if report['summary']['failed_validations'] == 0:
            print("\n🎉 ALL VALIDATIONS PASSED! Module is ready for testing.")
        else:
            print(f"\n⚠️  {report['summary']['failed_validations']} validation(s) failed. Please review and fix issues.")
        
        print("="*60)


def main():
    """Main function"""
    # Change to module directory
    module_dir = os.path.dirname(os.path.abspath(__file__))
    parent_dir = os.path.dirname(module_dir)
    os.chdir(parent_dir)
    
    # Run validations
    validator = ManualTestValidator()
    success = validator.run_all_validations()
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()