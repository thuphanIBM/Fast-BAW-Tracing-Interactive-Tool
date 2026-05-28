#!/usr/bin/env python3
"""
Fast BAW Tracing Configuration Tool - Jupyter Notebook Version
This script enables/disables tracing on BAW instances by patching WorkflowRuntime or BAStudio
Supports both Runtime and Authoring environments
No pod restart required - changes take effect immediately
"""

import subprocess
import json
import sys
import yaml
from typing import List, Dict, Optional, Tuple
from IPython.display import display, HTML, clear_output
import ipywidgets as widgets


class FastBAWTrace:
    """Fast BAW Tracing Configuration Tool"""
    
    # Centralized trace specification definitions
    TRACE_SPECS = [
        {
            'name': 'All components: *=all',
            'value': '*=all',
            'description': 'All components'
        },
        {
            'name': 'Info level: *=info',
            'value': '*=info',
            'description': 'Info level'
        },
        {
            'name': 'Workflow only: com.ibm.bpm.*=all',
            'value': 'com.ibm.bpm.*=all',
            'description': 'Workflow only'
        },
        {
            'name': 'REST API: com.ibm.bpm.rest.*=all',
            'value': 'com.ibm.bpm.rest.*=all',
            'description': 'REST API'
        },
        {
            'name': 'Process execution: com.ibm.bpm.wle.*=all',
            'value': 'com.ibm.bpm.wle.*=all',
            'description': 'Process execution'
        },
        {
            'name': 'Case: *=info:com.ibm.casemgmt.*=all',
            'value': '*=info:com.ibm.casemgmt.*=all',
            'description': 'Case'
        }
    ]
    
    def __init__(self):
        self.current_namespace = None
        self.workflow_runtimes = []
        self.cr_data = None
    
    @classmethod
    def get_trace_spec_options(cls):
        """Get trace specification options for UI dropdowns"""
        options = [(spec['name'], spec['value']) for spec in cls.TRACE_SPECS]
        options.append(('Custom', 'custom'))
        return options
    
    @classmethod
    def print_trace_spec_menu(cls):
        """Print trace specification menu for CLI"""
        print("\nCommon trace specifications:")
        for idx, spec in enumerate(cls.TRACE_SPECS, 1):
            print(f"  {idx}. {spec['name']}")
        print(f"  {len(cls.TRACE_SPECS) + 1}. Custom specification")
    
    @classmethod
    def get_trace_spec_by_choice(cls, choice):
        """Get trace specification value by menu choice number"""
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(cls.TRACE_SPECS):
                return cls.TRACE_SPECS[idx]['value']
        except (ValueError, IndexError):
            pass
        return None
        self.selected_runtimes = []
        self.cr_data = None
        
    def _run_command(self, command: List[str], timeout: int = 30) -> Tuple[bool, str, str]:
        """Run a shell command and return success status, stdout, and stderr
        
        Args:
            command: List of command arguments
            timeout: Timeout in seconds (default: 30)
        """
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            return result.returncode == 0, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return False, "", f"Command timed out after {timeout} seconds"
        except Exception as e:
            return False, "", str(e)
    
    def check_oc_login(self) -> bool:
        """Check if user is logged into OpenShift, prompt to login if not"""
        # Check current login status
        success, stdout, stderr = self._run_command(['oc', 'whoami'])
        
        if success:
            username = stdout.strip()
            
            # Get current server
            success_server, server_stdout, server_stderr = self._run_command(['oc', 'whoami', '--show-server'])
            current_server = server_stdout.strip() if success_server else "Unknown"
            
            print(f"✅ Logged in as: {username}")
            print(f"🌐 Current cluster: {current_server}")
            
            # Check if running in Jupyter
            try:
                get_ipython()
                in_jupyter = True
            except NameError:
                in_jupyter = False
            
            # Ask if user wants to switch cluster (both CLI and Jupyter modes)
            print("\n🔄 Do you want to switch to a different cluster?")
            response = input("Switch cluster? [y/N]: ").strip().lower()
            
            if response in ['y', 'yes']:
                return self._perform_login()
            
            return True
        else:
            print("❌ Not logged in to OpenShift.")
            
            # Prompt for login in both Jupyter and CLI modes
            print("\n🔐 Would you like to login now?")
            response = input("Login to OpenShift? [y/N]: ").strip().lower()
            
            if response in ['y', 'yes']:
                return self._perform_login()
            else:
                print("\n💡 Please login manually using:")
                print("   oc login <cluster-url>")
                return False
    
    def _perform_login(self) -> bool:
        """Perform OpenShift login with user input"""
        import getpass
        
        print("\n📝 Enter OpenShift cluster details:")
        cluster_url = input("Cluster URL (e.g., https://api.cluster.example.com:6443): ").strip()
        
        if not cluster_url:
            print("❌ Cluster URL is required")
            return False
        
        username = input("Username: ").strip()
        
        if not username:
            print("❌ Username is required")
            return False
        
        password = getpass.getpass("Password: ")
        
        if not password:
            print("❌ Password is required")
            return False
        
        print(f"\n🔄 Logging in to {cluster_url}...")
        
        # Attempt login
        success, stdout, stderr = self._run_command([
            'oc', 'login', cluster_url,
            '-u', username,
            '-p', password,
            '--insecure-skip-tls-verify=true'
        ])
        
        if success:
            print(f"✅ Successfully logged in!")
            # Verify login and show details
            success, stdout, stderr = self._run_command(['oc', 'whoami'])
            if success:
                print(f"✅ Logged in as: {stdout.strip()}")
            
            # Show server
            success_server, server_stdout, server_stderr = self._run_command(['oc', 'whoami', '--show-server'])
            if success_server:
                print(f"🌐 Connected to: {server_stdout.strip()}")
            
            return True
        else:
            print(f"❌ Login failed: {stderr}")
            print("\n💡 You can also login manually using:")
            print(f"   oc login {cluster_url}")
            return False
    
    def get_current_namespace(self) -> bool:
        """Get the current OpenShift namespace with option to switch"""
        success, stdout, stderr = self._run_command(['oc', 'project', '-q'])
        if success:
            self.current_namespace = stdout.strip()
            print(f"📍 Current namespace: {self.current_namespace}")
            
            # Ask if user wants to switch namespace
            print("\n🔄 Do you want to switch to a different namespace?")
            response = input("Switch namespace? [y/N]: ").strip().lower()
            
            if response in ['y', 'yes']:
                new_namespace = input("Enter namespace name: ").strip()
                if new_namespace:
                    success_switch, stdout_switch, stderr_switch = self._run_command(['oc', 'project', new_namespace])
                    if success_switch:
                        self.current_namespace = new_namespace
                        print(f"✅ Switched to namespace: {self.current_namespace}")
                    else:
                        print(f"❌ Failed to switch namespace: {stderr_switch}")
                        return False
            
            return True
        else:
            print("❌ Could not determine current namespace")
            return False
    
    def get_cr_data(self) -> Optional[Dict]:
        """Get the ICP4ACluster CR to determine environment type"""
        print(f"\n🔍 Checking ICP4ACluster CR in namespace: {self.current_namespace}")
        
        success, stdout, stderr = self._run_command([
            'oc', 'get', 'icp4acluster',
            '-n', self.current_namespace,
            '-o', 'json'
        ])
        
        if not success:
            print(f"⚠️  Could not get ICP4ACluster CR: {stderr}")
            return None
        
        try:
            data = json.loads(stdout)
            items = data.get('items', [])
            
            if not items:
                print(f"⚠️  No ICP4ACluster CR found in namespace")
                return None
            
            # Get the first CR
            self.cr_data = items[0]
            return self.cr_data
            
        except json.JSONDecodeError as e:
            print(f"❌ Failed to parse CR JSON: {e}")
            return None
    
    def detect_environment_type(self, runtime_name: str) -> str:
        """Detect if instance is Runtime or Authoring environment"""
        if not self.cr_data:
            self.get_cr_data()
        
        if not self.cr_data:
            print(f"⚠️  Cannot determine environment type, assuming Runtime")
            return "runtime"
        
        spec = self.cr_data.get('spec', {})
        
        # Extract instance name from runtime_name (remove icp4adeploy- prefix)
        instance_name = runtime_name.replace('icp4adeploy-', '')
        
        # Check for baw_configuration (Runtime)
        baw_config = spec.get('baw_configuration', [])
        for config in baw_config:
            if config.get('name') == instance_name:
                print(f"🏭 Detected RUNTIME environment for: {instance_name}")
                return "runtime"
        
        # Check for bastudio_configuration (Authoring)
        bastudio_config = spec.get('bastudio_configuration', {})
        if bastudio_config:
            print(f"✏️  Detected AUTHORING environment for: {instance_name}")
            return "authoring"
        
        # Default to runtime if not found
        print(f"⚠️  Environment type unclear, assuming RUNTIME for: {instance_name}")
        return "runtime"
    
    def list_workflow_runtimes(self) -> bool:
        """List all WorkflowRuntime instances in the current namespace"""
        print(f"\n🔍 Searching for WorkflowRuntime instances in namespace: {self.current_namespace}")
        
        success, stdout, stderr = self._run_command([
            'oc', 'get', 'workflowruntime',
            '-n', self.current_namespace,
            '-o', 'json'
        ])
        
        if not success:
            print(f"❌ Failed to get WorkflowRuntime instances: {stderr}")
            return False
        
        try:
            data = json.loads(stdout)
            items = data.get('items', [])
            
            if not items:
                print(f"⚠️  No WorkflowRuntime instances found in namespace: {self.current_namespace}")
                print(f"🔍 Checking for BAW Authoring (bastudio) environment...")
                
                # Check for bastudio pods
                success_pods, stdout_pods, stderr_pods = self._run_command([
                    'oc', 'get', 'pods',
                    '-n', self.current_namespace,
                    '-l', 'app.kubernetes.io/name=bastudio',
                    '-o', 'json'
                ])
                
                if success_pods:
                    pods_data = json.loads(stdout_pods)
                    bastudio_pods = pods_data.get('items', [])
                    
                    if bastudio_pods:
                        print(f"✅ Detected BAW Authoring (bastudio) environment")
                        print(f"   Found {len(bastudio_pods)} bastudio pod(s)")
                        
                        # Get CR name from bastudio deployment
                        cr_data = self.get_cr_data()
                        if cr_data:
                            cr_name = cr_data.get('metadata', {}).get('name', 'icp4adeploy')
                            runtime_name = f"{cr_name}-bastudio"
                            
                            # Add bastudio as a "runtime" for tracing purposes
                            self.workflow_runtimes = [{
                                'name': runtime_name,
                                'instance': 'bastudio',
                                'env_type': 'authoring',
                                'trace_spec': 'Not configured',
                                'status': 'Authoring Environment'
                            }]
                            
                            print(f"\n📋 Available BAW Authoring Instance:")
                            print(f"   1. {runtime_name} (Authoring)")
                            return True
                
                print(f"❌ No BAW Runtime or Authoring instances found in namespace: {self.current_namespace}")
                return False
            
            self.workflow_runtimes = []
            
            print("\n✅ Found WorkflowRuntime instances:\n")
            
            for idx, item in enumerate(items, 1):
                runtime_name = item['metadata']['name']
                
                # Extract BAW instance name
                if runtime_name.startswith('icp4adeploy-'):
                    baw_instance = runtime_name.replace('icp4adeploy-', '')
                else:
                    baw_instance = runtime_name
                
                # Detect environment type
                env_type = self.detect_environment_type(runtime_name)
                
                # Get trace status based on environment type
                if env_type == "runtime":
                    trace_spec = item.get('spec', {}).get('runtime_configuration', {}).get('logs', {}).get('trace_specification', '')
                    max_files = item.get('spec', {}).get('runtime_configuration', {}).get('logs', {}).get('max_files', 2)
                    max_filesize = item.get('spec', {}).get('runtime_configuration', {}).get('logs', {}).get('max_filesize', 20)
                else:
                    # For authoring, check bastudio_configuration.logs
                    trace_spec = item.get('spec', {}).get('bastudio_configuration', {}).get('logs', {}).get('trace_specification', '')
                    max_files = item.get('spec', {}).get('bastudio_configuration', {}).get('logs', {}).get('max_files', None)
                    max_filesize = item.get('spec', {}).get('bastudio_configuration', {}).get('logs', {}).get('max_file_size', None)
                
                status = "🟢 ENABLED" if trace_spec else "🔴 DISABLED"
                
                runtime_info = {
                    'index': idx,
                    'name': runtime_name,
                    'baw_instance': baw_instance,
                    'env_type': env_type,
                    'trace_spec': trace_spec,
                    'max_files': max_files,
                    'max_filesize': max_filesize,
                    'status': status
                }
                
                self.workflow_runtimes.append(runtime_info)
                
                print(f"  {idx}. {runtime_name}")
                print(f"     BAW Instance: {baw_instance}")
                print(f"     Environment: {env_type.upper()}")
                print(f"     Trace Status: {status}")
                if trace_spec:
                    print(f"     Trace Spec: {trace_spec}")
                if env_type == "runtime" and max_files is not None:
                    print(f"     Max Files: {max_files}, Max File Size: {max_filesize}MB")
                print()
            
            return True
            
        except json.JSONDecodeError as e:
            print(f"❌ Failed to parse JSON response: {e}")
            return False
    
    def get_current_trace(self, runtime_name: str) -> Optional[Dict]:
        """Get current trace configuration for a WorkflowRuntime or ICP4ACluster"""
        env_type = self.detect_environment_type(runtime_name)
        
        if env_type == "runtime":
            success, stdout, stderr = self._run_command([
                'oc', 'get', 'workflowruntime', runtime_name,
                '-n', self.current_namespace,
                '-o', 'jsonpath={.spec.runtime_configuration.logs}'
            ])
            
            if success:
                try:
                    return json.loads(stdout) if stdout else {}
                except:
                    return {}
        else:
            # For Authoring, read from ICP4ACluster CR
            cr_data = self.get_cr_data()
            if cr_data:
                trace_spec = cr_data.get('spec', {}).get('bastudio_configuration', {}).get('logs', {}).get('trace_specification', '')
                max_files = cr_data.get('spec', {}).get('bastudio_configuration', {}).get('logs', {}).get('max_files', None)
                max_filesize = cr_data.get('spec', {}).get('bastudio_configuration', {}).get('logs', {}).get('max_file_size', None)
                
                return {
                    'trace_specification': trace_spec,
                    'max_files': max_files,
                    'max_filesize': max_filesize
                }
        
        return None
    
    def enable_trace_runtime(self, runtime_name: str, trace_spec: str, max_files: int = 9, max_filesize: int = 55) -> bool:
        """Enable trace on a Runtime WorkflowRuntime
        
        This method patches BOTH WorkflowRuntime and ICP4ACluster CR to prevent
        operator reconciliation from reverting the changes.
        """
        print(f"\n⚙️  Enabling trace on RUNTIME WorkflowRuntime: {runtime_name}")
        print(f"   Trace Spec: {trace_spec}")
        print(f"   Max Files: {max_files}, Max File Size: {max_filesize}MB")
        print(f"   This will update both WorkflowRuntime and ICP4ACluster CR")
        
        # Extract instance name from runtime_name (remove icp4adeploy- prefix)
        instance_name = runtime_name.replace('icp4adeploy-', '')
        
        if not self.cr_data:
            self.get_cr_data()
        
        cr_name = self.cr_data['metadata']['name']
        
        patch_data = {
            "spec": {
                "runtime_configuration": {
                    "logs": {
                        "max_files": max_files,
                        "max_filesize": max_filesize,
                        "trace_specification": trace_spec
                    }
                }
            }
        }
        
        # Step 1: Update CR FIRST (before WorkflowRuntime)
        print(f"\n📝 Step 1: Updating ICP4ACluster CR for instance '{instance_name}'...")
        
        if not self.cr_data:
            print(f"❌ CR data not available. Cannot patch ICP4ACluster.")
            return False
        
        cr_name = self.cr_data['metadata']['name']
        
        # Find the instance index in baw_configuration array
        baw_config = self.cr_data.get('spec', {}).get('baw_configuration', [])
        instance_index = -1
        for idx, config in enumerate(baw_config):
            if config.get('name') == instance_name:
                instance_index = idx
                break
        
        if instance_index == -1:
            print(f"❌ Instance '{instance_name}' not found in CR baw_configuration")
            return False
        
        # Check if logs section exists in the CR
        instance_config = baw_config[instance_index]
        has_logs = 'logs' in instance_config
        
        if has_logs:
            # logs section exists, check individual fields
            logs_config = instance_config['logs']
            json_patch = []
            
            # For each field, use replace if exists, add if not
            for field, value in [
                ('trace_specification', trace_spec),
                ('max_files', max_files),
                ('max_filesize', max_filesize)
            ]:
                if field in logs_config:
                    json_patch.append({
                        "op": "replace",
                        "path": f"/spec/baw_configuration/{instance_index}/logs/{field}",
                        "value": value
                    })
                else:
                    json_patch.append({
                        "op": "add",
                        "path": f"/spec/baw_configuration/{instance_index}/logs/{field}",
                        "value": value
                    })
        else:
            # Use add to create entire logs section if it doesn't exist
            print(f"   Note: 'logs' section doesn't exist in CR, will create it")
            json_patch = [
                {
                    "op": "add",
                    "path": f"/spec/baw_configuration/{instance_index}/logs",
                    "value": {
                        "trace_specification": trace_spec,
                        "max_files": max_files,
                        "max_filesize": max_filesize
                    }
                }
            ]
        
        success, stdout, stderr = self._run_command([
            'oc', 'patch', 'icp4acluster', cr_name,
            '-n', self.current_namespace,
            '--type=json',
            '-p', json.dumps(json_patch)
        ])
        
        if not success:
            print(f"❌ Failed to patch ICP4ACluster CR: {stderr}")
            return False
        
        print(f"✅ ICP4ACluster CR patched successfully for instance '{instance_name}'")
        
        # Step 2: Update WorkflowRuntime for immediate effect
        print(f"\n📝 Step 2: Updating WorkflowRuntime for immediate effect...")
        success, stdout, stderr = self._run_command([
            'oc', 'patch', 'workflowruntime', runtime_name,
            '-n', self.current_namespace,
            '--type=merge',
            '-p', json.dumps(patch_data)
        ])
        
        if not success:
            print(f"❌ Failed to patch WorkflowRuntime: {stderr}")
            print(f"⚠️  CR was updated but WorkflowRuntime patch failed")
            return False
        
        print(f"✅ WorkflowRuntime patched successfully")
        
        # Step 3: Delete operator pod to force CR cache refresh
        print(f"\n📝 Step 3: Deleting operator pod to prevent cache-based reversion...")
        
        # Find the operator pod
        success, stdout, stderr = self._run_command([
            'oc', 'get', 'pods',
            '-n', self.current_namespace,
            '-l', 'name=ibm-cp4a-operator',
            '-o', 'jsonpath={.items[0].metadata.name}'
        ])
        
        if success and stdout.strip():
            operator_pod = stdout.strip()
            print(f"   Found operator pod: {operator_pod}")
            
            # Delete the operator pod to force cache refresh
            success, stdout, stderr = self._run_command([
                'oc', 'delete', 'pod', operator_pod,
                '-n', self.current_namespace,
                '--wait=false'
            ])
            
            if success:
                print(f"✅ Operator pod deleted successfully")
                print(f"   Kubernetes will automatically restart the operator")
                print(f"   New operator pod will load fresh CR with updated trace settings")
                print(f"   This prevents the operator from reverting changes using stale cache")
            else:
                print(f"⚠️  Failed to delete operator pod: {stderr}")
                print(f"   Operator may revert changes after ~6 minutes using stale cache")
                print(f"   Consider manually deleting operator pod if reversion occurs")
        else:
            print(f"⚠️  Could not find operator pod with label 'name=ibm-cp4a-operator'")
            print(f"   Trying alternative label 'app.kubernetes.io/name=ibm-cp4a-operator'...")
            
            # Try alternative label
            success, stdout, stderr = self._run_command([
                'oc', 'get', 'pods',
                '-n', self.current_namespace,
                '-l', 'app.kubernetes.io/name=ibm-cp4a-operator',
                '-o', 'jsonpath={.items[0].metadata.name}'
            ])
            
            if success and stdout.strip():
                operator_pod = stdout.strip()
                print(f"   Found operator pod: {operator_pod}")
                
                success, stdout, stderr = self._run_command([
                    'oc', 'delete', 'pod', operator_pod,
                    '-n', self.current_namespace,
                    '--wait=false'
                ])
                
                if success:
                    print(f"✅ Operator pod deleted successfully")
                else:
                    print(f"⚠️  Failed to delete operator pod: {stderr}")
            else:
                print(f"⚠️  Could not find operator pod: {stderr}")
                print(f"   Operator may revert changes after ~6 minutes")
        
        print(f"\n🎉 Trace enabled successfully on {runtime_name}")
        print("⚡ Changes take effect immediately - no pod restart required!")
        print("🔒 Changes persisted in CR - operator will maintain these settings")
        print("♻️  Operator pod restarted to prevent cache-based reversion")
        return True
    
    def enable_trace_authoring(self, runtime_name: str, trace_spec: str, max_files: int = 2, max_filesize: int = 20, auto_restart: bool = False) -> bool:
        """Enable trace on an Authoring environment (BAStudio)
        
        Args:
            runtime_name: Name of the runtime
            trace_spec: Trace specification string
            max_files: Maximum number of log files
            max_filesize: Maximum file size in MB
            auto_restart: If True, automatically restart pod without prompting (for Jupyter mode)
        """
        print(f"\n⚙️  Enabling trace on AUTHORING environment: {runtime_name}")
        print(f"   Trace Spec: {trace_spec}")
        print(f"   Max Files: {max_files}, Max File Size: {max_filesize}MB")
        print(f"   This will update both CR and ConfigMap")
        
        # Step 1: Update ICP4ACluster CR spec.bastudio_configuration.logs
        print(f"\n📝 Step 1: Updating ICP4ACluster CR...")
        
        # Get CR name
        if not self.cr_data:
            self.get_cr_data()
        
        if not self.cr_data:
            print("❌ Cannot get CR data")
            return False
        
        cr_name = self.cr_data['metadata']['name']
        
        # Update bastudio_configuration.logs in CR
        patch_data = {
            "spec": {
                "bastudio_configuration": {
                    "logs": {
                        "trace_specification": trace_spec,
                        "max_files": max_files,
                        "max_file_size": max_filesize
                    }
                }
            }
        }
        
        success, stdout, stderr = self._run_command([
            'oc', 'patch', 'icp4acluster', cr_name,
            '-n', self.current_namespace,
            '--type=merge',
            '-p', json.dumps(patch_data)
        ])
        
        if not success:
            print(f"❌ Failed to update CR: {stderr}")
            return False
        
        print(f"✅ CR updated successfully")
        
        # Step 2: Update ConfigMap with trace-specification.xml
        print(f"\n📝 Step 2: Updating ConfigMap...")
        
        configmap_name = f"{cr_name}-bastudio-overrides-configmap"
        
        # Get current configmap
        success, stdout, stderr = self._run_command([
            'oc', 'get', 'configmap', configmap_name,
            '-n', self.current_namespace,
            '-o', 'yaml'
        ])
        
        if not success:
            print(f"⚠️  ConfigMap {configmap_name} not found, creating new one...")
            # Create new configmap with trace-specification.xml
            trace_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<server>
  <logging consoleFormat="json"
          consoleLogLevel="INFO"
          consoleSource="message,trace,accessLog,ffdc,audit"
          traceFormat="ENHANCED"
          traceSpecification="{trace_spec}"
          messageFormat="SIMPLE"
          maxFiles="{max_files}"
          maxFileSize="{max_filesize}"/>
</server>'''
            
            configmap_data = {
                "apiVersion": "v1",
                "kind": "ConfigMap",
                "metadata": {
                    "name": configmap_name,
                    "namespace": self.current_namespace
                },
                "data": {
                    "trace-specification.xml": trace_xml
                }
            }
            
            # Write to temp file and apply
            import tempfile
            with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
                yaml.dump(configmap_data, f)
                temp_file = f.name
            
            success, stdout, stderr = self._run_command([
                'oc', 'apply', '-f', temp_file,
                '-n', self.current_namespace
            ])
            
            import os
            os.unlink(temp_file)
            
            if not success:
                print(f"❌ Failed to create ConfigMap: {stderr}")
                return False
        else:
            # Update existing configmap with trace-specification.xml
            try:
                configmap = yaml.safe_load(stdout)
                if 'data' not in configmap:
                    configmap['data'] = {}
                
                # Create trace-specification.xml content
                trace_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<server>
  <logging consoleFormat="json"
          consoleLogLevel="INFO"
          consoleSource="message,trace,accessLog,ffdc,audit"
          traceFormat="ENHANCED"
          traceSpecification="{trace_spec}"
          messageFormat="SIMPLE"
          maxFiles="{max_files}"
          maxFileSize="{max_filesize}"/>
</server>'''
                
                configmap['data']['trace-specification.xml'] = trace_xml
                
                # Write to temp file and apply
                import tempfile
                with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
                    yaml.dump(configmap, f)
                    temp_file = f.name
                
                success, stdout, stderr = self._run_command([
                    'oc', 'apply', '-f', temp_file,
                    '-n', self.current_namespace
                ])
                
                import os
                os.unlink(temp_file)
                
                if not success:
                    print(f"❌ Failed to update ConfigMap: {stderr}")
                    return False
                    
            except Exception as e:
                print(f"❌ Failed to parse/update ConfigMap: {e}")
                return False
        
        print(f"✅ ConfigMap updated successfully")
        print(f"\n✅ ConfigMap updated successfully")
        print(f"\n⚡ Changes applied:")
        print(f"   • CR updated: spec.bastudio_configuration.logs")
        print(f"   • ConfigMap updated: {configmap_name}")
        
        # Handle pod restart based on auto_restart parameter
        print(f"\n⚠️  Note: Operator will reconcile, but pod restart needed for immediate effect")
        
        if auto_restart:
            # Jupyter mode - automatically restart without prompting
            print(f"🔄 Automatically restarting bastudio pod...")
            success, stdout, stderr = self._run_command([
                'oc', 'delete', 'pod',
                '-l', 'app.kubernetes.io/name=bastudio',
                '-n', self.current_namespace
            ], timeout=120)
            
            if success:
                print(f"✅ Bastudio pod deleted successfully")
                print(f"   Kubernetes will automatically recreate it with new configuration")
                print(f"   Wait a few moments for the pod to restart...")
            else:
                print(f"❌ Failed to delete pod: {stderr}")
                print(f"   You can manually restart with:")
                print(f"   oc delete pod -l app.kubernetes.io/name=bastudio -n {self.current_namespace}")
        else:
            # CLI mode - ask for confirmation
            response = input("🔄 Restart bastudio pod now? [Y/n]: ").strip().lower()
            
            if response in ['', 'y', 'yes']:
                print(f"\n🔄 Restarting bastudio pod...")
                success, stdout, stderr = self._run_command([
                    'oc', 'delete', 'pod',
                    '-l', 'app.kubernetes.io/name=bastudio',
                    '-n', self.current_namespace
                ], timeout=120)
                
                if success:
                    print(f"✅ Bastudio pod deleted successfully")
                    print(f"   Kubernetes will automatically recreate it with new configuration")
                    print(f"   Wait a few moments for the pod to restart...")
                else:
                    print(f"❌ Failed to delete pod: {stderr}")
                    print(f"   You can manually restart with:")
                    print(f"   oc delete pod -l app.kubernetes.io/name=bastudio -n {self.current_namespace}")
            else:
                print(f"\n💡 To restart manually later, run:")
                print(f"   oc delete pod -l app.kubernetes.io/name=bastudio -n {self.current_namespace}")
        
        return True
    
    def enable_trace(self, runtime_name: str, trace_spec: str, max_files: int = 2, max_filesize: int = 20, auto_restart: bool = False) -> bool:
        """Enable trace on a WorkflowRuntime (auto-detect environment type)"""
        env_type = self.detect_environment_type(runtime_name)
        
        if env_type == "runtime":
            return self.enable_trace_runtime(runtime_name, trace_spec, max_files, max_filesize)
        else:
            return self.enable_trace_authoring(runtime_name, trace_spec, max_files, max_filesize, auto_restart)
    
    def disable_trace_runtime(self, runtime_name: str) -> bool:
        """Disable trace on a Runtime WorkflowRuntime
        
        This method patches BOTH WorkflowRuntime and ICP4ACluster CR to prevent
        operator reconciliation from reverting the changes.
        """
        print(f"\n⚙️  Disabling trace on RUNTIME WorkflowRuntime: {runtime_name}")
        print(f"   This will update both WorkflowRuntime and ICP4ACluster CR")
        
        # Extract instance name from runtime_name (remove icp4adeploy- prefix)
        instance_name = runtime_name.replace('icp4adeploy-', '')
        
        patch_data = {
            "spec": {
                "runtime_configuration": {
                    "logs": {
                        "trace_specification": "*=info"
                    }
                }
            }
        }
        
        # Step 0: Force operator to reconcile BEFORE making changes
        print(f"\n📝 Step 0: Forcing operator to reconcile current state...")
        
        if self.cr_data:
            import time
            timestamp = str(int(time.time()))
            cr_name = self.cr_data['metadata']['name']
            
            annotation_patch = {
                "metadata": {
                    "annotations": {
                        "icp4a.ibm.com/pre-trace-reconcile": timestamp
                    }
                }
            }
            
            success, stdout, stderr = self._run_command([
                'oc', 'patch', 'icp4acluster', cr_name,
                '-n', self.current_namespace,
                '--type=merge',
                '-p', json.dumps(annotation_patch)
            ])
            
            if success:
                print(f"✅ Pre-reconciliation triggered - waiting 10 seconds for operator to refresh cache...")
                time.sleep(10)
            else:
                print(f"⚠️  Failed to trigger pre-reconciliation: {stderr}")
        
        # Step 1: Update CR FIRST (before WorkflowRuntime)
        print(f"\n📝 Step 1: Updating ICP4ACluster CR for instance '{instance_name}'...")
        
        if not self.cr_data:
            print(f"❌ CR data not available. Cannot patch ICP4ACluster.")
            return False
        
        cr_name = self.cr_data['metadata']['name']
        
        # Find the instance index in baw_configuration array
        baw_config = self.cr_data.get('spec', {}).get('baw_configuration', [])
        instance_index = -1
        for idx, config in enumerate(baw_config):
            if config.get('name') == instance_name:
                instance_index = idx
                break
        
        if instance_index == -1:
            print(f"❌ Instance '{instance_name}' not found in CR baw_configuration")
            return False
        
        # Use JSON Patch to update only the specific array element
        json_patch = [
            {
                "op": "replace",
                "path": f"/spec/baw_configuration/{instance_index}/logs/trace_specification",
                "value": ""
            }
        ]
        
        success, stdout, stderr = self._run_command([
            'oc', 'patch', 'icp4acluster', cr_name,
            '-n', self.current_namespace,
            '--type=json',
            '-p', json.dumps(json_patch)
        ])
        
        if not success:
            print(f"❌ Failed to patch ICP4ACluster CR: {stderr}")
            return False
        
        print(f"✅ ICP4ACluster CR patched successfully for instance '{instance_name}'")
        
        # Step 2: Update WorkflowRuntime for immediate effect
        print(f"\n📝 Step 2: Updating WorkflowRuntime for immediate effect...")
        success, stdout, stderr = self._run_command([
            'oc', 'patch', 'workflowruntime', runtime_name,
            '-n', self.current_namespace,
            '--type=merge',
            '-p', json.dumps(patch_data)
        ])
        
        if not success:
            print(f"❌ Failed to patch WorkflowRuntime: {stderr}")
            print(f"⚠️  CR was updated but WorkflowRuntime patch failed")
            return False
        
        print(f"✅ WorkflowRuntime patched successfully")
        
        # Step 3: Add annotation to trigger post-change reconciliation
        print(f"\n📝 Step 3: Adding annotation to trigger reconciliation...")
        
        import time
        timestamp = str(int(time.time()))
        
        annotation_patch = {
            "metadata": {
                "annotations": {
                    "icp4a.ibm.com/trace-update-timestamp": timestamp
                }
            }
        }
        
        success, stdout, stderr = self._run_command([
            'oc', 'patch', 'icp4acluster', cr_name,
            '-n', self.current_namespace,
            '--type=merge',
            '-p', json.dumps(annotation_patch)
        ])
        
        if success:
            print(f"✅ Annotation added - operator will reconcile immediately")
        else:
            print(f"⚠️  Failed to add annotation: {stderr}")
            print(f"   Operator may take up to 6 minutes to reconcile")
        
        print(f"\n🎉 Trace disabled successfully on {runtime_name}")
        print("⚡ Changes take effect immediately - no pod restart required!")
        print("🔒 Changes persisted in CR - operator will reconcile from updated CR")
        return True
    
    def disable_trace_authoring(self, runtime_name: str) -> bool:
        """Disable trace on an Authoring environment (BAStudio)"""
        print(f"\n⚙️  Disabling trace on AUTHORING environment: {runtime_name}")
        
        # Step 1: Update CR to clear trace specification
        if not self.cr_data:
            self.get_cr_data()
        
        if not self.cr_data:
            print("❌ Cannot get CR data")
            return False
        
        cr_name = self.cr_data['metadata']['name']
        
        print(f"\n📝 Step 1: Clearing trace specification in CR...")
        
        patch_data = {
            "spec": {
                "bastudio_configuration": {
                    "logs": {
                        "trace_specification": ""
                    }
                }
            }
        }
        
        success, stdout, stderr = self._run_command([
            'oc', 'patch', 'icp4acluster', cr_name,
            '-n', self.current_namespace,
            '--type=merge',
            '-p', json.dumps(patch_data)
        ])
        
        if not success:
            print(f"❌ Failed to update CR: {stderr}")
            return False
        
        print(f"✅ CR updated successfully")
        
        # Step 2: Remove trace-specification.xml from ConfigMap
        print(f"\n📝 Step 2: Removing trace configuration from ConfigMap...")
        
        configmap_name = f"{cr_name}-bastudio-overrides-configmap"
        
        # Get current configmap
        success, stdout, stderr = self._run_command([
            'oc', 'get', 'configmap', configmap_name,
            '-n', self.current_namespace,
            '-o', 'yaml'
        ])
        
        if success:
            try:
                configmap = yaml.safe_load(stdout)
                if 'data' in configmap and 'trace-specification.xml' in configmap['data']:
                    # Remove the trace-specification.xml key
                    del configmap['data']['trace-specification.xml']
                    
                    # Write to temp file and apply
                    import tempfile
                    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
                        yaml.dump(configmap, f)
                        temp_file = f.name
                    
                    success, stdout, stderr = self._run_command([
                        'oc', 'apply', '-f', temp_file,
                        '-n', self.current_namespace
                    ])
                    
                    import os
                    os.unlink(temp_file)
                    
                    if not success:
                        print(f"❌ Failed to update ConfigMap: {stderr}")
                        return False
                    
                    print(f"✅ ConfigMap updated successfully")
                else:
                    print(f"ℹ️  No trace configuration found in ConfigMap")
                    
            except Exception as e:
                print(f"❌ Failed to parse/update ConfigMap: {e}")
                return False
        else:
            print(f"ℹ️  ConfigMap not found (this is OK)")
        
        print(f"\n✅ Trace disabled successfully")
        print(f"⚠️  Note: You may need to restart the bastudio pod for changes to take effect")
        
        return True
    
    def disable_trace(self, runtime_name: str) -> bool:
        """Disable trace on a WorkflowRuntime (auto-detect environment type)"""
        env_type = self.detect_environment_type(runtime_name)
        
        if env_type == "runtime":
            return self.disable_trace_runtime(runtime_name)
        else:
            return self.disable_trace_authoring(runtime_name)
    
    def view_trace(self, runtime_name: str):
        """View current trace configuration"""
        print(f"\n📋 WorkflowRuntime: {runtime_name}")
        env_type = self.detect_environment_type(runtime_name)
        print(f"   Environment: {env_type.upper()}")
        
        trace_config = self.get_current_trace(runtime_name)
        
        if trace_config:
            if env_type == "runtime":
                trace_spec = trace_config.get('trace_specification', '')
                max_files = trace_config.get('max_files', 'N/A')
                max_filesize = trace_config.get('max_filesize', 'N/A')
                
                if trace_spec:
                    print(f"✅ Current trace specification: {trace_spec}")
                    print(f"   Max Files: {max_files}")
                    print(f"   Max File Size: {max_filesize}MB")
                else:
                    print("🔴 Trace is currently DISABLED")
            else:
                trace_spec = trace_config.get('trace_specification', '')
                if trace_spec:
                    print(f"✅ Current trace specification: {trace_spec}")
                else:
                    print("🔴 Trace is currently DISABLED")
        else:
            print("🔴 Trace is currently DISABLED")
    
    def get_pod_name(self, runtime_name: str, env_type: str) -> Optional[str]:
        """Get the pod name for a BAW instance"""
        # Get CR name
        if not self.cr_data:
            self.get_cr_data()
        
        if not self.cr_data:
            print("❌ Cannot get CR data for pod name detection")
            return None
        
        cr_name = self.cr_data['metadata']['name']
        
        if env_type == "authoring":
            # For authoring: cr_name-bastudio-deployment
            pod_prefix = f"{cr_name}-bastudio-deployment"
            success, stdout, stderr = self._run_command([
                'oc', 'get', 'pods',
                '-n', self.current_namespace,
                '-o', 'jsonpath={.items[*].metadata.name}'
            ])
            
            if success and stdout:
                # Find pod that starts with the prefix
                pods = stdout.strip().split()
                for pod in pods:
                    if pod.startswith(pod_prefix):
                        return pod
        else:
            # For runtime: cr_name-{instance}-baw-server
            baw_instance = runtime_name.replace('icp4adeploy-', '')
            pod_prefix = f"{cr_name}-{baw_instance}-baw-server-0"
            success, stdout, stderr = self._run_command([
                'oc', 'get', 'pods',
                '-n', self.current_namespace,
                '-o', 'jsonpath={.items[*].metadata.name}'
            ])
            
            if success and stdout:
                # Find pod that starts with the prefix
                pods = stdout.strip().split()
                for pod in pods:
                    if pod.startswith(pod_prefix):
                        return pod
        
        return None
    
    def download_logs(self, runtime_name: str, log_types: List[str] = None) -> bool:
        """Download logs from a BAW instance
        
        Args:
            runtime_name: Name of the WorkflowRuntime
            log_types: List of log types to download. Options: 'trace', 'liberty-message', 'messages', 'ffdc', 'verbosegc', 'all'
                      Default is ['all'] which downloads everything
        """
        import os
        import tarfile
        from datetime import datetime
        
        # Default to all if not specified
        if log_types is None or 'all' in log_types:
            log_types = ['all']
        
        env_type = self.detect_environment_type(runtime_name)
        baw_instance = runtime_name.replace('icp4adeploy-', '')
        
        print(f"\n📥 Downloading logs for: {runtime_name} ({env_type.upper()})")
        print(f"   Log types: {', '.join(log_types)}")
        
        # Get pod name
        pod_name = self.get_pod_name(runtime_name, env_type)
        if not pod_name:
            print(f"❌ Could not find pod for {runtime_name}")
            return False
        
        print(f"   Pod: {pod_name}")
        
        # Determine log path based on environment type
        if env_type == "authoring":
            log_path = "/logs/application/BAS"
        else:
            log_path = f"/logs/application/{pod_name}"
        
        print(f"   Log path: {log_path}")
        
        # Create output directory
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = f"baw_logs_{baw_instance}_{timestamp}"
        os.makedirs(output_dir, exist_ok=True)
        
        print(f"   Output directory: {output_dir}")
        
        # Build find command based on log types
        if 'all' in log_types:
            print(f"   Downloading all files from {log_path}...")
            find_cmd = [
                'oc', 'exec', pod_name,
                '-n', self.current_namespace,
                '--', 'find', log_path, '-type', 'f'
            ]
        else:
            # Build find command with name patterns
            print(f"   Downloading selected log types...")
            name_patterns = []
            
            if 'trace' in log_types:
                name_patterns.extend(['-name', 'trace*.log', '-o'])
            if 'liberty-message' in log_types:
                name_patterns.extend(['-name', 'liberty-message*', '-o'])
            if 'messages' in log_types:
                name_patterns.extend(['-name', 'messages*', '-o'])
            if 'verbosegc' in log_types:
                name_patterns.extend(['-name', 'verbosegc*', '-o'])
            if 'ffdc' in log_types:
                name_patterns.extend(['-path', '*/ffdc/*', '-o'])
            
            # Remove last '-o' if present
            if name_patterns and name_patterns[-1] == '-o':
                name_patterns = name_patterns[:-1]
            
            if not name_patterns:
                print(f"❌ No valid log types specified")
                return False
            
            find_cmd = [
                'oc', 'exec', pod_name,
                '-n', self.current_namespace,
                '--', 'find', log_path, '-type', 'f', '(', *name_patterns, ')'
            ]
        
        # List files
        success, stdout, stderr = self._run_command(find_cmd)
        
        if not success:
            print(f"❌ Failed to list files in {log_path}: {stderr}")
            return False
        
        if not stdout.strip():
            print(f"⚠️  No files found matching the selected log types")
            return False
        
        # Get list of all files
        all_files = stdout.strip().split('\n')
        downloaded_files = []
        
        print(f"   Found {len(all_files)} files to download")
        
        for file_path in all_files:
            if not file_path:
                continue
            
            # Get relative path from log_path
            relative_path = file_path.replace(log_path + '/', '')
            local_file = os.path.join(output_dir, relative_path)
            
            # Create subdirectories if needed
            local_dir = os.path.dirname(local_file)
            if local_dir and not os.path.exists(local_dir):
                os.makedirs(local_dir, exist_ok=True)
            
            # Download the file
            success, stdout, stderr = self._run_command([
                'oc', 'exec', pod_name,
                '-n', self.current_namespace,
                '--', 'cat', file_path
            ])
            
            if success:
                with open(local_file, 'w') as f:
                    f.write(stdout)
                downloaded_files.append(relative_path)
                
                # Show progress for every 5 files
                if len(downloaded_files) % 5 == 0:
                    print(f"   Downloaded {len(downloaded_files)} files...")
            else:
                print(f"   ⚠️  Failed to download: {relative_path}")
        
        if downloaded_files:
            print(f"   ✅ Downloaded all {len(downloaded_files)} files")
            
            # Create tar.gz archive
            print(f"   Creating archive...")
            archive_name = f"{output_dir}.tar.gz"
            with tarfile.open(archive_name, "w:gz") as tar:
                tar.add(output_dir, arcname=os.path.basename(output_dir))
            
            print(f"\n✅ Logs downloaded successfully!")
            print(f"   Directory: {output_dir}")
            print(f"   Archive: {archive_name}")
            print(f"   Total files: {len(downloaded_files)}")
            
            # Show some example files
            print(f"\n   Sample files downloaded:")
            for file in downloaded_files[:10]:
                print(f"     - {file}")
            if len(downloaded_files) > 10:
                print(f"     ... and {len(downloaded_files) - 10} more files")
            
            return True
        else:
            print(f"\n⚠️  No log files were downloaded")
            return False


def create_interactive_ui():
    """Create interactive UI for Jupyter notebook"""
    
    tracer = FastBAWTrace()
    
    # Check login and get namespace
    if not tracer.check_oc_login():
        return
    
    if not tracer.get_current_namespace():
        return
    
    if not tracer.list_workflow_runtimes():
        return
    
    # Create widgets
    print("\n" + "="*60)
    print("  Interactive Fast BAW Tracing Configuration")
    print("="*60 + "\n")
    
    # Instance selection
    instance_options = [
        (f"{rt['name']} ({rt['env_type'].upper()}) - {rt['status']}", rt['name'])
        for rt in tracer.workflow_runtimes
    ]
    instance_options.insert(0, ("All instances", "ALL"))
    
    instance_selector = widgets.SelectMultiple(
        options=instance_options,
        description='Instances:',
        disabled=False,
        layout=widgets.Layout(width='700px', height='150px')
    )
    
    # Action selection
    action_selector = widgets.RadioButtons(
        options=[
            ('Enable Trace', 'enable'),
            ('Disable Trace', 'disable'),
            ('View Current Trace', 'view'),
            ('Download Logs', 'download')
        ],
        description='Action:',
        disabled=False
    )
    
    # Trace specification options - use centralized function
    trace_spec_selector = widgets.Dropdown(
        options=FastBAWTrace.get_trace_spec_options(),
        description='Trace Spec:',
        disabled=False,
        layout=widgets.Layout(width='600px')
    )
    
    custom_trace_input = widgets.Text(
        placeholder='Enter custom trace specification',
        description='Custom:',
        disabled=True,
        layout=widgets.Layout(width='600px')
    )
    
    # Max files and filesize inputs (for Runtime env)
    max_files_input = widgets.IntText(
        value=2,
        description='Max Files:',
        disabled=False,
        layout=widgets.Layout(width='300px')
    )
    
    max_filesize_input = widgets.IntText(
        value=20,
        description='Max Size (MB):',
        disabled=False,
        style={'description_width': '120px'},
        layout=widgets.Layout(width='300px')
    )
    
    # Log type selection (for Download action)
    log_type_selector = widgets.SelectMultiple(
        options=[
            ('All logs', 'all'),
            ('Trace logs', 'trace'),
            ('Liberty message logs', 'liberty-message'),
            ('Messages logs', 'messages'),
            ('FFDC logs', 'ffdc'),
            ('Verbose GC logs', 'verbosegc')
        ],
        value=['all'],
        description='Log Types:',
        disabled=True,
        layout=widgets.Layout(width='500px', height='120px')
    )
    
    # Auto-restart checkbox (for Authoring environment)
    auto_restart_checkbox = widgets.Checkbox(
        value=True,
        description='Auto-restart bastudio pod after trace config (Authoring only)',
        disabled=False,
        style={'description_width': 'initial'},
        layout=widgets.Layout(width='500px')
    )
    
    # Output area
    output = widgets.Output()
    
    # Execute button
    execute_button = widgets.Button(
        description='Execute',
        button_style='success',
        tooltip='Execute the selected action',
        icon='check'
    )
    
    # Handle trace spec selection change
    def on_trace_spec_change(change):
        if change['new'] == 'custom':
            custom_trace_input.disabled = False
        else:
            custom_trace_input.disabled = True
    
    trace_spec_selector.observe(on_trace_spec_change, names='value')
    
    # Handle action change
    def on_action_change(change):
        action = change['new']
        
        # Update button text based on action
        action_names = {
            'enable': 'Enable Trace',
            'disable': 'Disable Trace',
            'view': 'View Trace',
            'download': 'Download Logs'
        }
        execute_button.description = action_names.get(action, 'Execute')
        
        # Show/hide sections based on action
        if action == 'enable':
            trace_spec_selector.disabled = False
            max_files_input.disabled = False
            max_filesize_input.disabled = False
            log_type_selector.disabled = True
            if trace_spec_selector.value == 'custom':
                custom_trace_input.disabled = False
            # Show trace and log settings sections
            trace_spec_header.layout.display = 'block'
            trace_spec_selector.layout.display = 'block'
            custom_trace_input.layout.display = 'block'
            log_settings_header.layout.display = 'block'
            log_settings_box.layout.display = 'flex'
            authoring_settings_header.layout.display = 'block'
            auto_restart_checkbox.layout.display = 'block'
            log_types_header.layout.display = 'none'
            log_type_selector.layout.display = 'none'
        elif action == 'download':
            trace_spec_selector.disabled = True
            custom_trace_input.disabled = True
            max_files_input.disabled = True
            max_filesize_input.disabled = True
            log_type_selector.disabled = False
            # Hide trace and log settings, show log types
            trace_spec_header.layout.display = 'none'
            trace_spec_selector.layout.display = 'none'
            custom_trace_input.layout.display = 'none'
            log_settings_header.layout.display = 'none'
            log_settings_box.layout.display = 'none'
            authoring_settings_header.layout.display = 'none'
            auto_restart_checkbox.layout.display = 'none'
            log_types_header.layout.display = 'block'
            log_type_selector.layout.display = 'block'
        else:  # disable or view
            trace_spec_selector.disabled = True
            custom_trace_input.disabled = True
            max_files_input.disabled = True
            max_filesize_input.disabled = True
            log_type_selector.disabled = True
            # Hide all optional sections
            trace_spec_header.layout.display = 'none'
            trace_spec_selector.layout.display = 'none'
            custom_trace_input.layout.display = 'none'
            log_settings_header.layout.display = 'none'
            log_settings_box.layout.display = 'none'
            authoring_settings_header.layout.display = 'none'
            auto_restart_checkbox.layout.display = 'none'
            log_types_header.layout.display = 'none'
            log_type_selector.layout.display = 'none'
    
    action_selector.observe(on_action_change, names='value')
    
    # Handle execute button click
    def on_execute_click(b):
        with output:
            clear_output()
            
            selected_instances = list(instance_selector.value)
            
            if not selected_instances:
                print("❌ Please select at least one instance")
                return
            
            # Handle "ALL" selection
            if "ALL" in selected_instances:
                selected_instances = [rt['name'] for rt in tracer.workflow_runtimes]
            
            action = action_selector.value
            
            print(f"\n🚀 Executing action: {action.upper()}")
            print(f"📦 Selected instances: {len(selected_instances)}")
            print("-" * 60)
            
            for runtime_name in selected_instances:
                if action == 'enable':
                    # Get trace specification
                    if trace_spec_selector.value == 'custom':
                        trace_spec = custom_trace_input.value.strip()
                        if not trace_spec:
                            print(f"❌ Custom trace specification cannot be empty")
                            continue
                    else:
                        trace_spec = trace_spec_selector.value
                    
                    # Get max files and filesize
                    max_files = max_files_input.value
                    max_filesize = max_filesize_input.value
                    
                    tracer.enable_trace(runtime_name, trace_spec, max_files, max_filesize, auto_restart=auto_restart_checkbox.value)
                    
                elif action == 'disable':
                    tracer.disable_trace(runtime_name)
                    
                elif action == 'view':
                    tracer.view_trace(runtime_name)
                    
                elif action == 'download':
                    # Get selected log types
                    log_types = list(log_type_selector.value)
                    tracer.download_logs(runtime_name, log_types)
            
            print("\n" + "="*60)
            print("✅ Operation completed!")
            
            #print("✅ Please wait around 3 minutes before reproducing the problem and collecting logs!")
            print("="*60)
    
    execute_button.on_click(on_execute_click)
    
    # Create header widgets that can be hidden/shown
    trace_spec_header = widgets.HTML("<br><h3>Trace Specification (for Enable action):</h3>")
    log_settings_header = widgets.HTML("<br><h3>Log Settings (for Runtime environment):</h3>")
    log_settings_box = widgets.HBox([max_files_input, max_filesize_input])
    authoring_settings_header = widgets.HTML("<br><h3>Authoring Environment Settings:</h3>")
    log_types_header = widgets.HTML("<br><h3>Log Types (for Download action):</h3>")
    
    # Set initial state - hide log types section for default "Enable Trace" action
    log_types_header.layout.display = 'none'
    log_type_selector.layout.display = 'none'
    
    # Layout
    ui = widgets.VBox([
        widgets.HTML("<h3>Select BAW Instances:</h3>"),
        instance_selector,
        widgets.HTML("<br><h3>Select Action:</h3>"),
        action_selector,
        trace_spec_header,
        trace_spec_selector,
        custom_trace_input,
        log_settings_header,
        log_settings_box,
        authoring_settings_header,
        auto_restart_checkbox,
        log_types_header,
        log_type_selector,
        widgets.HTML("<br>"),
        execute_button,
        widgets.HTML("<br><h3>Output:</h3>"),
        output
    ])
    
    display(ui)


def run_cli_mode():
    """Run in CLI mode (non-interactive)"""
    tracer = FastBAWTrace()
    
    print("\n" + "="*60)
    print("  Fast BAW Tracing Configuration Tool")
    print("="*60 + "\n")
    
    # Check login and get namespace
    if not tracer.check_oc_login():
        return
    
    if not tracer.get_current_namespace():
        return
    
    if not tracer.list_workflow_runtimes():
        return
    
    # Prompt for instance selection
    print("\nSelect WorkflowRuntime instance:")
    print("  Enter instance number(s) separated by comma, or 'all' for all instances")
    selection = input("Selection: ").strip()
    
    if selection.lower() == 'all':
        selected_runtimes = [(rt['name'], rt['env_type']) for rt in tracer.workflow_runtimes]
        print(f"✅ Selected all {len(selected_runtimes)} instances")
    else:
        try:
            indices = [int(x.strip()) for x in selection.split(',')]
            selected_runtimes = []
            for idx in indices:
                if 1 <= idx <= len(tracer.workflow_runtimes):
                    rt = tracer.workflow_runtimes[idx-1]
                    selected_runtimes.append((rt['name'], rt['env_type']))
                else:
                    print(f"⚠️  Invalid index: {idx}")
            
            if not selected_runtimes:
                print("❌ No valid instances selected")
                return
            
            print(f"✅ Selected {len(selected_runtimes)} instance(s)")
        except ValueError:
            print("❌ Invalid selection format")
            return
    
    # Prompt for action
    print("\nSelect action:")
    print("  e - Enable trace")
    print("  d - Disable trace")
    print("  v - View current trace")
    print("  l - Download logs")
    action = input("Action [e/d/v/l]: ").strip().lower()
    
    if action == 'e':
        # Prompt for trace specification using centralized function
        FastBAWTrace.print_trace_spec_menu()
        
        num_specs = len(FastBAWTrace.TRACE_SPECS)
        choice = input(f"\nSelect trace specification (1-{num_specs + 1}) or press Enter for default [1]: ").strip()
        
        if choice == '' or choice == '1':
            trace_spec = FastBAWTrace.TRACE_SPECS[0]['value']
        else:
            trace_spec = FastBAWTrace.get_trace_spec_by_choice(choice)
            if trace_spec is None:
                # Check if it's the custom option
                if choice == str(num_specs + 1):
                    trace_spec = input("Enter custom trace specification: ").strip()
                    if not trace_spec:
                        print("❌ Trace specification cannot be empty")
                        return
                else:
                    print("❌ Invalid choice")
                    return
        
        # Prompt for max files and filesize (for Runtime env)
        max_files_input = input("\nEnter max files (default 2): ").strip()
        max_files = int(max_files_input) if max_files_input else 2
        
        max_filesize_input = input("Enter max file size in MB (default 20): ").strip()
        max_filesize = int(max_filesize_input) if max_filesize_input else 20
        
        print(f"\n✅ Selected trace specification: {trace_spec}")
        print(f"✅ Max files: {max_files}, Max file size: {max_filesize}MB")
        print()
        
        for runtime_name, env_type in selected_runtimes:
            tracer.enable_trace(runtime_name, trace_spec, max_files, max_filesize)
            print()
    
    elif action == 'd':
        print()
        for runtime_name, env_type in selected_runtimes:
            tracer.disable_trace(runtime_name)
            print()
    
    elif action == 'v':
        print()
        for runtime_name, env_type in selected_runtimes:
            tracer.view_trace(runtime_name)
            print()
    
    elif action == 'l':
        # Prompt for log types
        print("\nSelect log types to download:")
        print("  1. All logs")
        print("  2. Trace logs only")
        print("  3. Liberty message logs only")
        print("  4. Messages logs only")
        print("  5. FFDC logs only")
        print("  6. Verbose GC logs only")
        print("  7. Custom selection (comma-separated: trace,liberty-message,messages,ffdc,verbosegc)")
        
        choice = input("\nSelect log types (1-7) or press Enter for all [1]: ").strip()
        
        if choice == '' or choice == '1':
            log_types = ['all']
        elif choice == '2':
            log_types = ['trace']
        elif choice == '3':
            log_types = ['liberty-message']
        elif choice == '4':
            log_types = ['messages']
        elif choice == '5':
            log_types = ['ffdc']
        elif choice == '6':
            log_types = ['verbosegc']
        elif choice == '7':
            custom_types = input("Enter log types (comma-separated): ").strip()
            log_types = [t.strip() for t in custom_types.split(',') if t.strip()]
            if not log_types:
                print("❌ No log types specified")
                return
        else:
            print("❌ Invalid choice")
            return
        
        print(f"\n✅ Selected log types: {', '.join(log_types)}")
        print()
        
        for runtime_name, env_type in selected_runtimes:
            tracer.download_logs(runtime_name, log_types)
            print()
    
    else:
        print("❌ Invalid action")
        return
    
    print("="*60)
    print("✅ Operation completed successfully!\n")
    #print("✅ Please wait around 3 minutes before reproducing the problem and collecting logs!")
    print("="*60)


# Main execution
if __name__ == "__main__":
    # Check if running in Jupyter
    try:
        get_ipython()
        # Running in Jupyter - use interactive UI
        create_interactive_ui()
    except NameError:
        # Running in terminal - use CLI mode
        run_cli_mode()

# Made with Bob
