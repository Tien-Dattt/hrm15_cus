#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Automated test runner for Leave Management Module
This script runs all tests and generates a comprehensive report
"""

import os
import sys
import subprocess
import json
from datetime import datetime
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class LeaveManagementTestRunner:
    """Test runner for Leave Management Module"""
    
    def __init__(self, odoo_path='/home/datnt/Odoo15_core', db_name='leave_test'):
        self.odoo_path = odoo_path
        self.db_name = db_name
        self.test_results = {}
        self.start_time = datetime.now()
        
    def run_test_suite(self, test_module, test_class=None):
        """Run a specific test suite"""
        logger.info(f"Running test suite: {test_module}")
        
        cmd = [
            'python3', 'odoo-bin',
            '-d', self.db_name,
            '--test-enable',
            '--stop-after-init',
            '--log-level=test',
            '-i', 'leave_management'
        ]
        
        if test_class:
            cmd.extend(['--test-tags', f'{test_module}.{test_class}'])
        else:
            cmd.extend(['--test-tags', test_module])
            
        try:
            result = subprocess.run(
                cmd,
                cwd=self.odoo_path,
                capture_output=True,
                text=True,
                timeout=300  # 5 minutes timeout
            )
            
            self.test_results[test_module] = {
                'returncode': result.returncode,
                'stdout': result.stdout,
                'stderr': result.stderr,
                'success': result.returncode == 0
            }
            
            if result.returncode == 0:
                logger.info(f"✅ {test_module} - PASSED")
            else:
                logger.error(f"❌ {test_module} - FAILED")
                logger.error(f"Error: {result.stderr}")
                
        except subprocess.TimeoutExpired:
            logger.error(f"⏰ {test_module} - TIMEOUT")
            self.test_results[test_module] = {
                'returncode': -1,
                'stdout': '',
                'stderr': 'Test timed out after 5 minutes',
                'success': False
            }
        except Exception as e:
            logger.error(f"💥 {test_module} - EXCEPTION: {e}")
            self.test_results[test_module] = {
                'returncode': -2,
                'stdout': '',
                'stderr': str(e),
                'success': False
            }
    
    def setup_test_database(self):
        """Setup test database with test data"""
        logger.info("Setting up test database...")
        
        # Create/update database with module
        cmd = [
            'python3', 'odoo-bin',
            '-d', self.db_name,
            '--stop-after-init',
            '-i', 'leave_management',
            '--without-demo=False'
        ]
        
        try:
            result = subprocess.run(
                cmd,
                cwd=self.odoo_path,
                capture_output=True,
                text=True,
                timeout=600  # 10 minutes for setup
            )
            
            if result.returncode == 0:
                logger.info("✅ Database setup completed")
                return True
            else:
                logger.error("❌ Database setup failed")
                logger.error(f"Error: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"💥 Database setup exception: {e}")
            return False
    
    def run_all_tests(self):
        """Run all test suites"""
        logger.info("🚀 Starting Leave Management Module Test Suite")
        
        # Setup database first
        if not self.setup_test_database():
            logger.error("❌ Cannot proceed without database setup")
            return False
        
        # Test suites to run
        test_suites = [
            'leave_management.tests.test_bug_fixes',
            'leave_management.tests.test_core_functionality',
            'leave_management.tests.test_hr_leave_workflow',
            'leave_management.tests.test_hr_leave_security',
            'leave_management.tests.test_hr_leave_performance'
        ]
        
        # Run each test suite
        for suite in test_suites:
            self.run_test_suite(suite)
        
        # Generate report
        self.generate_report()
        
        return self.all_tests_passed()
    
    def all_tests_passed(self):
        """Check if all tests passed"""
        return all(result['success'] for result in self.test_results.values())
    
    def generate_report(self):
        """Generate comprehensive test report"""
        end_time = datetime.now()
        duration = end_time - self.start_time
        
        report = {
            'test_run_info': {
                'start_time': self.start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'duration_seconds': duration.total_seconds(),
                'odoo_path': self.odoo_path,
                'database': self.db_name
            },
            'summary': {
                'total_suites': len(self.test_results),
                'passed_suites': sum(1 for r in self.test_results.values() if r['success']),
                'failed_suites': sum(1 for r in self.test_results.values() if not r['success']),
                'success_rate': (sum(1 for r in self.test_results.values() if r['success']) / len(self.test_results) * 100) if self.test_results else 0
            },
            'detailed_results': self.test_results
        }
        
        # Save JSON report
        report_file = f'test_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        # Generate markdown report
        self.generate_markdown_report(report, report_file.replace('.json', '.md'))
        
        # Print summary
        self.print_summary(report)
        
        logger.info(f"📊 Test report saved to: {report_file}")
    
    def generate_markdown_report(self, report, filename):
        """Generate markdown test report"""
        with open(filename, 'w') as f:
            f.write("# Leave Management Module - Test Report\n\n")
            
            # Summary
            f.write("## 📊 Test Summary\n\n")
            f.write(f"- **Start Time:** {report['test_run_info']['start_time']}\n")
            f.write(f"- **End Time:** {report['test_run_info']['end_time']}\n")
            f.write(f"- **Duration:** {report['test_run_info']['duration_seconds']:.2f} seconds\n")
            f.write(f"- **Database:** {report['test_run_info']['database']}\n\n")
            
            f.write(f"- **Total Test Suites:** {report['summary']['total_suites']}\n")
            f.write(f"- **Passed:** {report['summary']['passed_suites']}\n")
            f.write(f"- **Failed:** {report['summary']['failed_suites']}\n")
            f.write(f"- **Success Rate:** {report['summary']['success_rate']:.1f}%\n\n")
            
            # Overall status
            if report['summary']['failed_suites'] == 0:
                f.write("## ✅ Overall Status: PASSED\n\n")
            else:
                f.write("## ❌ Overall Status: FAILED\n\n")
            
            # Detailed results
            f.write("## 📋 Detailed Results\n\n")
            
            for suite_name, result in report['detailed_results'].items():
                status = "✅ PASSED" if result['success'] else "❌ FAILED"
                f.write(f"### {suite_name} - {status}\n\n")
                
                if not result['success']:
                    f.write("**Error Details:**\n")
                    f.write(f"```\n{result['stderr']}\n```\n\n")
                
                if result['stdout']:
                    f.write("**Output:**\n")
                    f.write(f"```\n{result['stdout'][:1000]}...\n```\n\n")
    
    def print_summary(self, report):
        """Print test summary to console"""
        print("\n" + "="*60)
        print("🧪 LEAVE MANAGEMENT MODULE - TEST RESULTS")
        print("="*60)
        
        print(f"⏱️  Duration: {report['test_run_info']['duration_seconds']:.2f} seconds")
        print(f"📊 Total Suites: {report['summary']['total_suites']}")
        print(f"✅ Passed: {report['summary']['passed_suites']}")
        print(f"❌ Failed: {report['summary']['failed_suites']}")
        print(f"📈 Success Rate: {report['summary']['success_rate']:.1f}%")
        
        print("\n📋 Suite Results:")
        for suite_name, result in report['detailed_results'].items():
            status = "✅ PASSED" if result['success'] else "❌ FAILED"
            print(f"  {suite_name}: {status}")
        
        if report['summary']['failed_suites'] == 0:
            print("\n🎉 ALL TESTS PASSED! Module is ready for deployment.")
        else:
            print(f"\n⚠️  {report['summary']['failed_suites']} test suite(s) failed. Please review and fix issues.")
        
        print("="*60)


def main():
    """Main function"""
    # Parse command line arguments
    odoo_path = sys.argv[1] if len(sys.argv) > 1 else '/home/datnt/Odoo15_core'
    db_name = sys.argv[2] if len(sys.argv) > 2 else 'leave_test'
    
    # Run tests
    runner = LeaveManagementTestRunner(odoo_path, db_name)
    success = runner.run_all_tests()
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()