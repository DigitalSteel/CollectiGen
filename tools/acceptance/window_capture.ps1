$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = New-Object System.Text.UTF8Encoding($false)
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$request = [Console]::In.ReadToEnd() | ConvertFrom-Json
Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
public static class AcceptanceWindowCapture {
    delegate bool Callback(IntPtr hwnd, IntPtr data);
    [StructLayout(LayoutKind.Sequential)] struct Rect { public int left, top, right, bottom; }
    [DllImport("user32.dll")] static extern bool EnumWindows(Callback callback, IntPtr data);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr hwnd);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr hwnd);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr hwnd, out Rect rect);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr hwnd, StringBuilder text, int size);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr hwnd, StringBuilder text, int size);
    [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr hwnd, IntPtr dc, uint flags);
    [DllImport("user32.dll")] static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);
    [DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr hwnd);
    [DllImport("user32.dll")] static extern IntPtr GetWindowDpiAwarenessContext(IntPtr hwnd);
    static void Identity(int pid, string executable, long birth) {
        using (var p=Process.GetProcessById(pid)) {
            if(p.HasExited || p.StartTime.ToUniversalTime().ToFileTimeUtc()!=birth ||
               !String.Equals(Path.GetFullPath(p.MainModule.FileName),Path.GetFullPath(executable),StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("process_identity_changed");
        }
    }
    static string Text(IntPtr hwnd, bool className) {
        var text=new StringBuilder(1024);
        if(className)GetClassName(hwnd,text,text.Capacity);else GetWindowText(hwnd,text,text.Capacity);
        if(text.Length>=1023)throw new InvalidOperationException("capture_title_bound");
        return text.ToString();
    }
    static void WindowIdentity(IntPtr hwnd,int pid,string title) {
        uint owner;GetWindowThreadProcessId(hwnd,out owner);
        if(owner!=pid || !IsWindowVisible(hwnd) || Text(hwnd,false)!=title)
            throw new InvalidOperationException("capture_window_identity_changed");
    }
    public static object Capture(int pid,string executable,long birth,string title) {
        IntPtr previous=SetThreadDpiAwarenessContext(new IntPtr(-4));
        if(previous==IntPtr.Zero)throw new InvalidOperationException("capture_dpi_context_unavailable");
        try { return CapturePhysical(pid,executable,birth,title); }
        finally { SetThreadDpiAwarenessContext(previous); }
    }
    static object CapturePhysical(int pid,string executable,long birth,string title) {
        Identity(pid,executable,birth);
        if(String.IsNullOrEmpty(title) || title.Length>512)throw new InvalidOperationException("exact_capture_window_required");
        var owned=new List<IntPtr>();
        EnumWindows(delegate(IntPtr hwnd,IntPtr data){uint owner;GetWindowThreadProcessId(hwnd,out owner);if(owner==pid && IsWindowVisible(hwnd))owned.Add(hwnd);return true;},IntPtr.Zero);
        if(owned.Count>32)throw new InvalidOperationException("capture_window_bound");
        var matches=new List<IntPtr>();
        foreach(var hwnd in owned) {
            // Shell namespace/authentication/standard file dialogs are never captured.
            if(Text(hwnd,true)=="#32770")throw new InvalidOperationException("capture_native_dialog_refused");
            if(Text(hwnd,false)==title)matches.Add(hwnd);
        }
        if(matches.Count!=1)throw new InvalidOperationException("capture_window_count_"+matches.Count);
        var target=matches[0];WindowIdentity(target,pid,title);
        // Match the target's own raster coordinates: unaware WinForms paints
        // logical pixels, while per-monitor-aware Qt paints physical pixels.
        IntPtr targetContext=GetWindowDpiAwarenessContext(target);
        if(targetContext==IntPtr.Zero || SetThreadDpiAwarenessContext(targetContext)==IntPtr.Zero)
            throw new InvalidOperationException("capture_target_dpi_context_unavailable");
        uint dpi=GetDpiForWindow(target);
        if(IsIconic(target))throw new InvalidOperationException("capture_minimized_hold");
        Rect rect;if(!GetWindowRect(target,out rect))throw new InvalidOperationException("capture_rect_unavailable");
        int width=rect.right-rect.left,height=rect.bottom-rect.top;
        if(width<=0 || height<=0 || width>4096 || height>2304)throw new InvalidOperationException("capture_dimensions_bound");
        using(var bitmap=new Bitmap(width,height,PixelFormat.Format24bppRgb)) {
            using(var graphics=Graphics.FromImage(bitmap)) {
                IntPtr dc=graphics.GetHdc();bool rendered;
                try { rendered=PrintWindow(target,dc,2); } finally { graphics.ReleaseHdc(dc); }
                if(!rendered)throw new InvalidOperationException("target_surface_capture_failed_no_fallback");
            }
            WindowIdentity(target,pid,title);Identity(pid,executable,birth);
            Rect after;
            if(GetDpiForWindow(target)!=dpi || !GetWindowRect(target,out after) || after.left!=rect.left || after.top!=rect.top || after.right!=rect.right || after.bottom!=rect.bottom)
                throw new InvalidOperationException("capture_window_geometry_changed");
            using(var stream=new MemoryStream()) {
                bitmap.Save(stream,ImageFormat.Png);
                if(stream.Length>8000000)throw new InvalidOperationException("capture_encoded_bound");
                return new {png_base64=Convert.ToBase64String(stream.ToArray()),width=width,height=height,x=rect.left,y=rect.top,hwnd=target.ToInt64(),window=title,dpi=dpi,pixel_space="window_dpi_context",method="PrintWindow_target_surface_no_desktop_fallback"};
            }
        }
    }
}
'@ -ReferencedAssemblies System.Drawing
try {
    $result = [AcceptanceWindowCapture]::Capture([int]$request.pid,[string]$request.executable,[long]$request.created_filetime,[string]$request.window)
    ConvertTo-Json -InputObject @{ok=$true;result=@($result)} -Depth 5 -Compress
} catch {
    ConvertTo-Json -InputObject @{ok=$false;error=$_.Exception.GetBaseException().Message} -Depth 3 -Compress
    exit 2
}
