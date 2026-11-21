// Disposable native accessibility target; no network, desktop input or production data.
using System;
using System.IO;
using System.Windows.Forms;
public class InactiveFixtureForm : Form {
    protected override bool ShowWithoutActivation { get { return true; } }
}
public static class AcceptanceWindow {
    [STAThread] public static void Main(string[] args) {
        string root=Path.GetFullPath(args[0]);
        if (!File.Exists(Path.Combine(root,"Data","qualification-sentinel.json"))) throw new Exception("fixture marker required");
        string saved=Path.Combine(root,"Data","saved.txt");
        var form=new InactiveFixtureForm { Text="CollectiGen Acceptance Fixture", Width=500, Height=280,
            StartPosition=FormStartPosition.Manual, Left=80, Top=80, BackColor=System.Drawing.Color.FromArgb(32,160,80) };
        if(args.Length>1 && args[1]=="occluder") {
            form.Text="Synthetic Capture Occluder";form.Width=600;form.Height=350;
            form.BackColor=System.Drawing.Color.Magenta;form.TopMost=true;
            form.Controls.Add(new Label {Text="Synthetic occluder",Left=20,Top=20,Width=300});
            Application.Run(form);return;
        }
        var text=new TextBox { AccessibleName="Draft value", Text="initial", Left=20, Top=20, Width=300 };
        var status=new Label { Text="Ready", Left=20, Top=60, Width=400 };
        var save=new Button { Text="Save fixture", Left=20, Top=100, Width=120 };
        var cancel=new Button { Text="Cancel draft", Left=160, Top=100, Width=120 };
        save.Click += delegate { File.WriteAllText(saved,text.Text); status.Text="Saved "+text.Text; };
        cancel.Click += delegate { text.Text=File.Exists(saved)?File.ReadAllText(saved):"initial";status.Text="Cancelled"; };
        var duplicate1=new Button { Text="Duplicate", Left=20, Top=150 };
        var duplicate2=new Button { Text="Duplicate", Left=160, Top=150 };
        var nativePicker=new Button { Text="Native picker", Left=300, Top=150, Width=120 };
        nativePicker.Click += delegate {
            using(var picker=new OpenFileDialog { Title="Acceptance native picker", InitialDirectory=root, CheckFileExists=false }) picker.ShowDialog(form);
        };
        duplicate1.Click += delegate { File.WriteAllText(Path.Combine(root,"Data","unexpected.txt"),"bad"); };
        duplicate2.Click += delegate { File.WriteAllText(Path.Combine(root,"Data","unexpected.txt"),"bad"); };
        form.Controls.AddRange(new Control[]{text,status,save,cancel,duplicate1,duplicate2,nativePicker});
        Application.Run(form);
    }
}
