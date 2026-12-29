using System.Diagnostics;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Shapes;
using System.Windows.Threading;
using System.Net.Http;
using Hardcodet.Wpf.TaskbarNotification;
using Velopack;
using Velopack.Sources;
using Color = System.Drawing.Color;

namespace RcTray;

// Значок в трее для серверов "claude remote-control".
//   Щелчок по папке  - запустить или остановить сервер.
//   Надпись "окно"   - открыть окно сервера (справа в строке папки).
//   Надпись "Инфо"   - открыть окно со сведениями о сессиях сервера (рядом с "окно").
//   Левая кнопка     - список папок.
//   Правая кнопка    - пункт "Выход": остановить все серверы и закрыть программу.
// Если сервер ждёт ответа на вопрос, его окно открывается само.
// Установленная программа при запуске обновляется из выпусков на GitHub.
public partial class App : Application
{
    static readonly TimeSpan Interval = TimeSpan.FromSeconds(5); // между опросами
    const string RepoUrl = "https://github.com/d8m1kkz/claude-remote-control-manager";
    const int ToolTipLimit = 63;
    const string WindowLabel = "окно";
    const string InfoLabel = "Инфо";
    static readonly Style LabelStyle = CreateLabelStyle();

    List<Server> servers = [];                    // последнее состояние
    readonly HashSet<string> opened = [];         // папки, окно которых уже открыто из-за вопроса
    readonly ContextMenu folderMenu = new();
    readonly ContextMenu exitMenu = new();
    readonly DispatcherTimer timer = new() { Interval = Interval };
    TaskbarIcon tray = null!;

    [STAThread]
    static void Main()
    {
        VelopackApp.Build().Run();
        var app = new App();
        app.InitializeComponent();
        app.Run();
    }

    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);
        StopOtherInstances();

        Grid.SetIsSharedSizeScope(folderMenu, true);
        var exit = new MenuItem { Header = "Выход" };
        exit.Click += (_, _) => StopAllAndExit();
        exitMenu.Items.Add(exit);

        tray = new TaskbarIcon
        {
            Icon = TrayIcons.Get(Color.Gray, 0),
            ToolTipText = "Серверы claude",
            MenuActivation = PopupActivationMode.LeftOrRightClick,
            NoLeftClickDelay = true,
            ContextMenu = exitMenu
        };
        // Меню выбирается по нажатой кнопке, а показывает его сам значок при отпускании
        tray.TrayLeftMouseDown += (_, _) =>
        {
            UpdateStatus();
            BuildFolderMenu();
            tray.ContextMenu = folderMenu;
        };
        tray.TrayRightMouseDown += (_, _) => tray.ContextMenu = exitMenu;

        UpdateStatus();
        timer.Tick += (_, _) => UpdateStatus();
        timer.Start();

        Update();
    }

    // Ставит новый выпуск, если он есть, и перезапускает программу; серверы продолжают работать
    async void Update()
    {
        var manager = new UpdateManager(new GithubSource(RepoUrl, null, false));
        if (!manager.IsInstalled) return; // запуск из bin, без установки
        try
        {
            var update = await manager.CheckForUpdatesAsync();
            if (update == null) return;
            await manager.DownloadUpdatesAsync(update);
            tray.Dispose();
            manager.ApplyUpdatesAndRestart(update);
        }
        catch (HttpRequestException)
        {
            // нет связи, проверим при следующем запуске
        }
    }

    // Закрывает ранее запущенную копию программы, чтобы работала только новая
    static void StopOtherInstances()
    {
        var current = Process.GetCurrentProcess();
        foreach (var process in Process.GetProcessesByName(current.ProcessName))
            if (process.Id != current.Id) process.Kill();
    }

    // Опрашивает rc.sh status, обновляет значок и подсказку, открывает окна с вопросами
    void UpdateStatus()
    {
        var result = Rc.Invoke("status");
        if (result.Code != 0)
        {
            tray.Icon = TrayIcons.Get(Color.Gray, 0);
            var error = "Ошибка: " + result.Err;
            tray.ToolTipText = error[..Math.Min(ToolTipLimit, error.Length)];
            return;
        }
        servers = Rc.Parse(result.Out);

        var running = servers.Where(s => s.State is "running" or "asking").ToList();
        var color = servers.Any(s => s.State == "failed") ? Color.Red
            : running.Count > 0 ? Color.LimeGreen
            : Color.Gray;
        tray.Icon = TrayIcons.Get(color, running.Count);

        var text = $"Работает: {running.Count} из {servers.Count}";
        foreach (var server in running) text += "\n" + server.Name;
        if (text.Length > ToolTipLimit) text = text[..(ToolTipLimit - 1)] + "…";
        tray.ToolTipText = text;

        foreach (var server in servers)
        {
            if (server.State != "asking") opened.Remove(server.Name);
            else if (opened.Add(server.Name)) Rc.Attach(server.Name);
        }
    }

    // Строит меню папок заново из свежего состояния
    void BuildFolderMenu()
    {
        folderMenu.Items.Clear();
        foreach (var server in servers)
            folderMenu.Items.Add(FolderItem(server));
    }

    // Щелчок по надписи "окно" открывает окно сервера, по "Инфо" - окно со сведениями,
    // по остальной строке - запускает или останавливает
    MenuItem FolderItem(Server server)
    {
        var name = new TextBlock { Text = server.Name };
        var info = LabelCell(server.State is "running" or "asking" ? InfoLabel : "", 18);
        var window = LabelCell(server.State != "stopped" ? WindowLabel : "", 0);

        var row = new Grid();
        AddColumn(row, "Name", name);
        AddColumn(row, "Info", info);
        AddColumn(row, "Window", window);

        var item = new MenuItem
        {
            // Папка с "_" в имени не должна терять этот знак
            Header = row,
            Icon = new Ellipse { Width = 12, Height = 12, Fill = DotBrush(server.State) }
        };
        // Click приходит уже после закрытия меню, поэтому место щелчка запоминается заранее
        object? clicked = null;
        item.PreviewMouseLeftButtonUp += (_, e) => clicked = e.OriginalSource;
        item.Click += (_, _) =>
        {
            if (clicked == window) Rc.Attach(server.Name);
            else if (clicked == info) InfoWindow.Open(server.Name);
            else Toggle(server);
        };
        return item;
    }

    // Надпись справа в строке папки, при наведении мышки подсвечивается
    static TextBlock LabelCell(string text, double left)
    {
        var cell = new TextBlock { Text = text, Margin = new Thickness(left, 0, 0, 0) };
        if (text != "") cell.Style = LabelStyle;
        return cell;
    }

    static Style CreateLabelStyle()
    {
        var style = new Style(typeof(TextBlock));
        style.Setters.Add(new Setter(TextBlock.PaddingProperty, new Thickness(6, 0, 6, 0)));
        style.Setters.Add(new Setter(TextBlock.BackgroundProperty, Brushes.Transparent));
        var hover = new Trigger { Property = UIElement.IsMouseOverProperty, Value = true };
        hover.Setters.Add(new Setter(TextBlock.BackgroundProperty, SystemColors.HighlightBrush));
        hover.Setters.Add(new Setter(TextBlock.ForegroundProperty, SystemColors.HighlightTextBrush));
        style.Triggers.Add(hover);
        return style;
    }

    static void AddColumn(Grid row, string group, TextBlock cell)
    {
        Grid.SetColumn(cell, row.ColumnDefinitions.Count);
        row.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto, SharedSizeGroup = group });
        row.Children.Add(cell);
    }

    static Brush DotBrush(string state) => state switch
    {
        "running" or "asking" => Brushes.LimeGreen,
        "failed" => Brushes.Red,
        _ => Brushes.Gray
    };

    void Toggle(Server server)
    {
        RunRc(server.State is "running" or "asking" ? "stop" : "start", server.Name);
        UpdateStatus();
    }

    // Выполняет команду rc.sh; при ошибке показывает её текст
    static void RunRc(params string[] args)
    {
        var result = Rc.Invoke(args);
        if (result.Code != 0) MessageBox.Show(result.Err, "rc.sh");
    }

    void StopAllAndExit()
    {
        timer.Stop();
        foreach (var server in servers.Where(s => s.State != "stopped"))
            Rc.Invoke("stop", server.Name);
        tray.Dispose();
        Shutdown();
    }
}
