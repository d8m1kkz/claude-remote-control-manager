using System.Diagnostics;
using System.Text;
using System.Text.Json;

namespace RcTray;

public record Server(string Name, string State);

public record Result(int Code, string Out, string Err);

// Вызовы rc.sh и rc-info.py в WSL
public static class Rc
{
    const string Distro = "Ubuntu";
    const string RcScript = "/home/dima/projects/claude-remote-control-manager/rc.sh";
    const string InfoScript = "/home/dima/projects/claude-remote-control-manager/rc-info.py";

    public static Result Invoke(params string[] args) => Read(RcScript, args);

    public static Result Info(string name) => Read(InfoScript, name);

    public static List<Server> Parse(string json) =>
        JsonSerializer.Deserialize<List<Server>>(json, JsonSerializerOptions.Web)!;

    // Открывает окно сервера
    public static void Attach(string name) =>
        Process.Start(new ProcessStartInfo("wsl.exe", ["-d", Distro, "-e", RcScript, "attach", name])
        {
            UseShellExecute = true
        });

    static Result Read(string script, params string[] args)
    {
        var info = new ProcessStartInfo("wsl.exe", ["-d", Distro, "-e", script, .. args])
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8
        };
        using var process = Process.Start(info)!;
        var output = process.StandardOutput.ReadToEnd();
        var error = process.StandardError.ReadToEnd();
        process.WaitForExit();
        return new Result(process.ExitCode, output, error.Trim());
    }
}
