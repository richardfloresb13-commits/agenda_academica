using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;

// Inicia el formulario original y autentica la cuenta desechable por la API de EntreRamos.
static class ArranqueWinForms
{
    [STAThread]
    static void Main()
    {
        var folder = AppDomain.CurrentDomain.BaseDirectory;
        var fixturePath = Path.Combine(folder, "sesion-ensayo.json");
        var fixture = new JavaScriptSerializer()
            .Deserialize<Dictionary<string, string>>(File.ReadAllText(fixturePath));
        File.Delete(fixturePath);
        var server = new Uri(fixture["url"]);
        if (!server.IsLoopback || server.Scheme != "http" || server.AbsolutePath != "/entreramos")
            throw new InvalidOperationException("El ensayo exige la API local de EntreRamos.");

        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        const BindingFlags privateInstance = BindingFlags.NonPublic | BindingFlags.Instance;
        var form = new Academia.Agenda();
        var agenda = typeof(Academia.Agenda);
        agenda.GetField("server", privateInstance).SetValue(form, server.AbsoluteUri);
        var signIn = agenda.GetMethod("SignIn", privateInstance);
        var stop = Path.Combine(folder, "fin-ensayo");
        var timer = new Timer { Interval = 300 };
        form.Shown += async (sender, args) =>
        {
            timer.Start();
            try
            {
                await (Task)signIn.Invoke(form, new object[] { fixture["rut"], fixture["password"] });
            }
            catch (Exception ex)
            {
                File.WriteAllText(Path.Combine(folder, "error-ensayo"), ex.GetBaseException().Message);
                File.WriteAllText(stop, "");
            }
            finally
            {
                fixture.Clear();
            }
        };
        timer.Tick += (sender, args) =>
        {
            if (!File.Exists(stop)) return;
            timer.Stop();
            form.Close();
        };
        form.FormClosing += (sender, args) =>
        {
            if (File.Exists(stop)) args.Cancel = false;
        };
        Application.Run(form);
        timer.Dispose();
        File.WriteAllText(Path.Combine(folder, "cerrado-ensayo"), "");
    }
}
