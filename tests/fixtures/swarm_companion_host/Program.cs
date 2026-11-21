// Real Swarm/Newtonsoft API fixture. No stubs and no normal Swarm startup/build.
using System;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.Loader;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Hosting.Server;
using Microsoft.AspNetCore.Hosting.Server.Features;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Newtonsoft.Json.Linq;
using SwarmUI.Accounts;
using SwarmUI.Backends;
using SwarmUI.Core;
using SwarmUI.Utils;
using SwarmUI.WebAPI;
using Host = SwarmUI.Core.Program;

namespace CollectiGenQualification;
public static class Fixture
{
    private static int checks, requests, received;
    private enum Stage { Bootstrap, Configuration, SessionDatabase, CompanionLoad, SessionSetup, HttpStart, Requests, Cleanup, Result }
    private static Stage stage = Stage.Bootstrap;
    private static void Check(bool condition)
    { checks++; if (!condition) throw new InvalidOperationException("Synthetic qualification check failed."); }

    public static async Task<int> Main(string[] args)
    {
        // Parent sets cwd before process creation, before any host static initializer.
        Console.SetOut(TextWriter.Null); Console.SetError(TextWriter.Null);
        if (args.Length != 1 || Path.GetFullPath(args[0]) != Environment.CurrentDirectory ||
            Directory.Exists(Path.Combine(args[0], ".git"))) return 2;
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(75));
        try
        {
            object result = await Run(args[0], deadline.Token);
            stage = Stage.Result;
            using var output = new FileStream(Path.Combine(args[0], "execution-result.json"), FileMode.CreateNew, FileAccess.Write);
            await JsonSerializer.SerializeAsync(output, result, cancellationToken: deadline.Token);
            return 0;
        }
        catch (Exception error)
        {
            // Aggregate failure only; never exception text, bodies or credentials.
            string category = error switch {
                FileNotFoundException or FileLoadException or TypeLoadException => "dependency",
                HttpRequestException => "http", OperationCanceledException => "timeout",
                IOException => "file_io", InvalidOperationException => "check_or_state",
                TargetInvocationException => "invocation", _ => "unexpected"
            };
            try
            {
                using var output = new FileStream(Path.Combine(args[0], "execution-result.json"), FileMode.CreateNew, FileAccess.Write);
                JsonSerializer.Serialize(output, new { status = "failed", checks, requests,
                    processId = Environment.ProcessId, stage = stage.ToString(), errorCategory = category });
            }
            catch { }
            return 1;
        }
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    private static async Task<object> Run(string root, CancellationToken cancel)
    {
        string data = Path.Combine(root, "synthetic-data");
        stage = Stage.Configuration;
        Directory.CreateDirectory(data);
        Host.NoPersist = true;
        Host.DataDir = data; Host.TempDir = Path.Combine(data, "temp");
        Host.SettingsFilePath = Path.Combine(data, "Settings.fds");
        Host.LockSettings = true;
        Host.ServerSettings.Maintenance.UserDBBackups = 0;
        Host.ServerSettings.Maintenance.CheckForUpdates = false;
        Host.ServerSettings.Logs.SaveLogToFile = false;
        Host.ServerSettings.Network.MaxNetworkRequestMegabytes = 1; // Kestrel imposes the tighter 4096-byte cap.
        Logs.MinimumLevel = Logs.LogLevel.None;
        Host.Backends = new BackendHandler { SaveFilePath = Path.Combine(data, "Backends.fds") };
        Check(Host.Backends.AllBackends.Count == 0);
        stage = Stage.SessionDatabase;
        Host.Sessions = new SessionHandler();
        WebApplication? app = null;
        try
        {
            // Loading public assembly/type and public PrepExtension is deliberate;
            // BuildExtension/PrepExtensions/private load contexts are never invoked.
            string companionPath = Path.Combine(root, "CollectiGenReadOnlyInventory.dll");
            stage = Stage.CompanionLoad;
            Assembly companion = AssemblyLoadContext.Default.LoadFromAssemblyPath(companionPath);
            Type extensionType = companion.GetType("CollectiGen.SwarmInventory.CollectiGenReadOnlyInventory", true)!;
            string extensionFolder = Path.Combine(root, "extension").Replace('\\', '/');
            Host.Extensions.PrepExtension(extensionType, false, new[] { extensionFolder });
            Extension extension = Host.Extensions.Extensions.Single();
            Check(extension.FilePath == extensionFolder + "/" && Host.Extensions.LoadedExtensionFolders.Contains("extension"));
            extension.PopulateMetadata(); extension.OnInit();
            Check(API.APIHandlers.Count == 1 && API.APIHandlers.ContainsKey("collectigenreadonlyinventory"));
            stage = Stage.SessionSetup;
            Session allowed = Host.Sessions.CreateSession("synthetic-loopback", "cgqualificationallow", false);
            Session denied = Host.Sessions.CreateSession("synthetic-loopback", "cgqualificationdeny", false);
            Check(!ReferenceEquals(allowed.User.CalculatedRole.Data.PermissionFlags, denied.User.CalculatedRole.Data.PermissionFlags));
            Check(!Host.Sessions.Roles.Values.Any(role => ReferenceEquals(role.Data.PermissionFlags, allowed.User.CalculatedRole.Data.PermissionFlags)));
            Grant(allowed, Permissions.ReadServerSettings, Permissions.ReadServerInfoPanels, Permissions.ViewBackendsList);
            Grant(denied);

            stage = Stage.HttpStart;
            var builder = WebApplication.CreateSlimBuilder(new WebApplicationOptions {
                Args = Array.Empty<string>(), EnvironmentName = "Production", ContentRootPath = root
            });
            builder.Configuration.Sources.Clear();
            builder.Logging.ClearProviders();
            builder.WebHost.ConfigureKestrel(options => {
                options.AddServerHeader = false;
                options.Limits.MaxRequestBodySize = 4096;
                options.Listen(IPAddress.Loopback, 0);
            });
            app = builder.Build();
            app.Run(async context => {
                if (Interlocked.Increment(ref received) > 12 || context.Request.Path != "/API/CollectiGenReadOnlyInventory")
                { context.Response.StatusCode = 404; return; }
                await API.HandleAsyncRequest(context);
            });
            await app.StartAsync(cancel);
            string address = app.Services.GetRequiredService<IServer>().Features.Get<IServerAddressesFeature>()!.Addresses.Single();
            var uri = new Uri(address);
            Check(uri.Scheme == "http" && uri.Host == "127.0.0.1" && uri.Port > 0);
            using var client = new HttpClient(new SocketsHttpHandler { UseProxy = false, AllowAutoRedirect = false })
                { BaseAddress = uri, Timeout = TimeSpan.FromSeconds(5) };
            string nonce = new('a', 32);
            JObject Body(string? session) => session is null ? new() { ["nonce"] = nonce } :
                new() { ["session_id"] = session, ["nonce"] = nonce };

            async Task<JsonElement> Post(JObject body, string? header = null)
            {
                Check(++requests <= 12);
                using var request = new HttpRequestMessage(HttpMethod.Post, "/API/CollectiGenReadOnlyInventory") {
                    Content = new StringContent(body.ToString(Newtonsoft.Json.Formatting.None), Encoding.UTF8, "application/json")
                };
                if (header is not null) request.Headers.TryAddWithoutValidation(header, "http://127.0.0.1");
                using var response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, cancel);
                await using var stream = await response.Content.ReadAsStreamAsync(cancel);
                using var memory = new MemoryStream();
                byte[] buffer = new byte[4096];
                int read;
                while ((read = await stream.ReadAsync(buffer, cancel)) != 0)
                { if (memory.Length + read > 65536) throw new InvalidOperationException(); memory.Write(buffer, 0, read); }
                return JsonDocument.Parse(memory.ToArray()).RootElement.Clone();
            }
            static bool Rejected(JsonElement result) =>
                (result.TryGetProperty("error", out _) || result.TryGetProperty("error_id", out _)) &&
                !result.TryGetProperty("process", out _) && !result.TryGetProperty("paths", out _);
            void Valid(JsonElement result)
            {
                Check(result.GetProperty("schema").GetString() == "collectigen.swarm.inventory.v1");
                Check(result.GetProperty("nonce").GetString() == nonce);
                Check(result.GetProperty("server_id").GetString() == Utilities.LoopPreventionID.ToString());
                Check(result.GetProperty("process").GetProperty("pid").GetInt32() == Environment.ProcessId);
                Check(result.GetProperty("paths").GetProperty("data").GetProperty("value").GetString() == data);
                Check(result.GetProperty("backends").GetArrayLength() == 0);
                Check(result.GetProperty("extensions").GetArrayLength() == 1 &&
                    result.GetProperty("extensions")[0].GetProperty("module_id").GetString() == companion.ManifestModule.ModuleVersionId.ToString());
                Check(result.GetProperty("source_identity").ValueKind == JsonValueKind.Null);
            }
            stage = Stage.Requests;
            Valid(await Post(Body(allowed.ID))); // 1 real session lookup and reflector removal of session_id
            Check(Rejected(await Post(Body(null)))); // 2 no session
            Check(Rejected(await Post(Body(new string('0', 64))))); // 3 nonexistent session
            Check(Rejected(await Post(Body(denied.ID)))); // 4 route permission
            Grant(allowed, Permissions.ReadServerSettings, Permissions.ViewBackendsList);
            Check(Rejected(await Post(Body(allowed.ID)))); // 5 server-info permission
            Grant(allowed, Permissions.ReadServerSettings, Permissions.ReadServerInfoPanels);
            Check(Rejected(await Post(Body(allowed.ID)))); // 6 backend permission
            Grant(allowed, Permissions.ReadServerSettings, Permissions.ReadServerInfoPanels, Permissions.ViewBackendsList);
            Check(Rejected(await Post(Body(allowed.ID), "Origin"))); // 7 origin
            Check(Rejected(await Post(Body(allowed.ID), "Forwarded"))); // 8 proxy
            var extra = Body(allowed.ID); extra["path"] = "synthetic-disallowed";
            Check(Rejected(await Post(extra))); // 9 no arbitrary path
            var malformed = Body(allowed.ID); malformed["nonce"] = "bad";
            Check(Rejected(await Post(malformed))); // 10 malformed nonce
            Check(++requests <= 12);
            using (var get = await client.GetAsync("/API/CollectiGenReadOnlyInventory", cancel))
                Check(get.StatusCode == HttpStatusCode.Redirect); // 11 actual upstream method handling
            Valid(await Post(Body(allowed.ID))); // 12 final session and incarnation still valid
            Check(requests == 12 && received == 12 && Host.Backends.AllBackends.Count == 0);
            return new { status = "passed", checks, requests, processId = Environment.ProcessId,
                serverIncarnation = Utilities.LoopPreventionID.ToString(),
                companionModule = companion.ManifestModule.ModuleVersionId.ToString(),
                realDispatch = true, normalLoaderQualified = false, installed = false };
        }
        finally
        {
            Stage previous = stage;
            stage = Stage.Cleanup;
            if (app is not null)
            {
                using var stop = new CancellationTokenSource(TimeSpan.FromSeconds(3));
                await app.StopAsync(stop.Token);
                await app.DisposeAsync();
            }
            Host.Sessions.Shutdown();
            stage = previous;
        }
    }

    private static void Grant(Session session, params PermInfo[] permissions)
    {
        session.User.CalculatedRole.Data.PermissionFlags.Clear();
        foreach (var permission in permissions) session.User.CalculatedRole.Data.PermissionFlags.Add(permission.ID);
    }
}
