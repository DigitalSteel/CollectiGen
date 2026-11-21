$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = New-Object System.Text.UTF8Encoding($false)
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$request = [Console]::In.ReadToEnd() | ConvertFrom-Json
Add-Type -AssemblyName Accessibility
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -AssemblyName WindowsBase
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using Accessibility;
using System.Windows.Automation;
using System.Text;
public static class AcceptanceAccessibility {
    [DllImport("oleacc.dll")] static extern int AccessibleObjectFromWindow(IntPtr hwnd, uint id, ref Guid iid, [MarshalAs(UnmanagedType.Interface)] out IAccessible result);
    [DllImport("oleacc.dll")] static extern int AccessibleChildren(IAccessible parent, int start, int count, [Out, MarshalAs(UnmanagedType.LPArray, SizeParamIndex=2)] object[] children, out int obtained);
    delegate bool EnumCallback(IntPtr hwnd, IntPtr data);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumCallback callback, IntPtr data);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr hwnd);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr hwnd, StringBuilder name, int size);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr hwnd, uint message, IntPtr wparam, IntPtr lparam);
    public sealed class Row {
        public string name, value, action, window;
        public int role, state, depth;
        public long hwnd;
        internal IAccessible node;
        internal object child;
        internal AutomationElement native;
    }
    static bool NativeDialog(IntPtr hwnd) {
        var name=new StringBuilder(256); GetClassName(hwnd,name,name.Capacity);
        return name.ToString()=="#32770";
    }
    static void NativeControls(IntPtr hwnd, List<Row> rows) {
        var window=AutomationElement.FromHandle(hwnd);
        string title=window.Current.Name;
        rows.Add(new Row {name=title,window=title,role=10,depth=0,hwnd=hwnd.ToInt64()});
        // Never enumerate shell trees, filenames, history or namespace content.
        // Query only these fixed standard dialog controls, and never read values.
        foreach (string label in new[]{"Folder:","File name:","Select Folder","Cancel","Open","OK"}) {
            var condition=new AndCondition(new PropertyCondition(AutomationElement.NameProperty,label),
                new OrCondition(new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Edit),
                    new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Button)));
            var controls=window.FindAll(TreeScope.Descendants,condition);
            if(controls.Count>8)throw new InvalidOperationException("native_control_bound");
            foreach(AutomationElement e in controls) {
                var c=e.Current;
                rows.Add(new Row{name=label,window=title,role=c.ControlType==ControlType.Edit?42:43,
                    state=c.IsEnabled?0:1,depth=1,hwnd=hwnd.ToInt64(),native=e,
                    action=c.ControlType==ControlType.Button?"Invoke":"SetValue"});
            }
        }
    }
    static void Identity(int pid, string executable, long birth) {
        using (var p = Process.GetProcessById(pid)) {
            if (p.HasExited || p.StartTime.ToUniversalTime().ToFileTimeUtc() != birth ||
                !String.Equals(Path.GetFullPath(p.MainModule.FileName), Path.GetFullPath(executable), StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("process_identity_changed");
        }
    }
    static void Walk(IAccessible node, object child, string window, IntPtr hwnd, int depth, List<Row> rows) {
        if (depth > 24 || rows.Count >= 2000) throw new InvalidOperationException("accessibility_tree_bound");
        var row = new Row { node=node, child=child, window=window, hwnd=hwnd.ToInt64(), depth=depth };
        row.name = node.get_accName(child) ?? "";
        row.role = Convert.ToInt32(node.get_accRole(child));
        row.state = Convert.ToInt32(node.get_accState(child));
        // Password values are never extracted.
        if ((row.state & 0x20000000) == 0) {
            try { row.value = node.get_accValue(child); } catch (COMException) { }
        }
        try { row.action = node.get_accDefaultAction(child); } catch (COMException) { }
        rows.Add(row);
        if (Convert.ToInt32(child) != 0) return;
        int count = node.accChildCount;
        if (count < 0 || count > 2000) throw new InvalidOperationException("accessibility_child_bound");
        if (count == 0) return;
        var children = new object[count]; int obtained;
        int hr = AccessibleChildren(node, 0, count, children, out obtained);
        if (hr < 0) Marshal.ThrowExceptionForHR(hr);
        for (int i=0; i<obtained; i++) {
            if (children[i] is int) Walk(node, children[i], window, hwnd, depth+1, rows);
            else if (children[i] is IAccessible) Walk((IAccessible)children[i], 0, window, hwnd, depth+1, rows);
            else throw new InvalidOperationException("unknown_accessibility_child");
        }
    }
    public static Row[] Read(int pid, string executable, long birth) {
        Identity(pid, executable, birth);
        var windows = new List<IntPtr>();
        EnumWindows(delegate(IntPtr hwnd, IntPtr data) {
            uint owner; GetWindowThreadProcessId(hwnd, out owner);
            if (owner == pid && IsWindowVisible(hwnd)) windows.Add(hwnd);
            return true;
        }, IntPtr.Zero);
        if (windows.Count > 32) throw new InvalidOperationException("window_bound");
        var rows = new List<Row>();
        bool hasNative=false;
        foreach(var hwnd in windows)if(NativeDialog(hwnd))hasNative=true;
        foreach (var hwnd in windows) {
            if(hasNative) { if(NativeDialog(hwnd))NativeControls(hwnd,rows); continue; }
            IAccessible root; var iid = new Guid("618736e0-3c3d-11cf-810c-00aa00389b71");
            int hr = AccessibleObjectFromWindow(hwnd, 0xfffffffc, ref iid, out root);
            if (hr != 0) Marshal.ThrowExceptionForHR(hr);
            Walk(root, 0, root.get_accName(0) ?? "", hwnd, 0, rows);
        }
        Identity(pid, executable, birth);
        return rows.ToArray();
    }
    public static object Execute(int pid, string executable, long birth, string operation, string name, int role, string window, string value, string fixtureRoot) {
        var rows = Read(pid, executable, birth);
        if (operation == "snapshot") return rows;
        var matches = new List<Row>();
        foreach (var r in rows) if (r.name == name && r.role == role && (String.IsNullOrEmpty(window) || r.window == window)) matches.Add(r);
        if (matches.Count != 1) throw new InvalidOperationException("selector_count_" + matches.Count);
        var target = matches[0];
        if ((target.state & 1) != 0 || (target.state & 0x8000) != 0) throw new InvalidOperationException("control_unavailable");
        Identity(pid, executable, birth);
        if(target.native!=null) {
            if(String.IsNullOrEmpty(window))throw new InvalidOperationException("native_dialog_title_required");
            if(operation=="invoke") ((InvokePattern)target.native.GetCurrentPattern(InvokePattern.Pattern)).Invoke();
            else if(operation=="set_value") {
                string selected=Path.GetFullPath(value), boundary=Path.GetFullPath(fixtureRoot).TrimEnd('\\')+"\\";
                if(role!=42 || !selected.StartsWith(boundary,StringComparison.OrdinalIgnoreCase))throw new InvalidOperationException("native_selection_outside_fixture");
                ((ValuePattern)target.native.GetCurrentPattern(ValuePattern.Pattern)).SetValue(selected);
            } else throw new InvalidOperationException("unsupported_native_dialog_operation");
            return new {dispatched=true,operation=operation,name=name,role=role};
        }
        if (operation == "invoke") {
            if (String.IsNullOrEmpty(target.action)) throw new InvalidOperationException("default_action_unavailable");
            target.node.accDoDefaultAction(target.child);
        } else if (operation == "set_value") {
            if (role != 42 || (target.state & 0x40) != 0 || (target.state & 0x20000000) != 0)
                throw new InvalidOperationException("editable_nonsecret_control_required");
            target.node.set_accValue(target.child, value);
        } else if (operation == "close") {
            if (target.depth != 0 || (role != 9 && role != 10 && role != 18)) throw new InvalidOperationException("top_level_window_required");
            if (!PostMessage(new IntPtr(target.hwnd), 0x0010, IntPtr.Zero, IntPtr.Zero)) throw new InvalidOperationException("normal_close_not_posted");
        } else throw new InvalidOperationException("unsupported_operation");
        // Dispatch is not completion: the runner requires a subsequent state assertion.
        return new { dispatched=true, operation=operation, name=name, role=role };
    }
}
'@ -ReferencedAssemblies @('Accessibility', [System.Windows.Automation.AutomationElement].Assembly.Location, [System.Windows.Automation.ControlType].Assembly.Location, [System.Windows.Rect].Assembly.Location)
try {
    $result = [AcceptanceAccessibility]::Execute([int]$request.pid, [string]$request.executable, [long]$request.created_filetime, [string]$request.operation, [string]$request.name, [int]$request.role, $request.window, $request.value, [string]$request.fixture_root)
    ConvertTo-Json -InputObject @{ok=$true;result=@($result)} -Depth 6 -Compress
} catch {
    ConvertTo-Json -InputObject @{ok=$false;error=$_.Exception.GetBaseException().Message} -Depth 3 -Compress
    exit 2
}
