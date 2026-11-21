using System;
using System.Collections.Generic;
using System.Linq;
using System.Net;
using System.Text.Json;
using System.Threading.Tasks;
using CollectiGen.SwarmInventory;
using Microsoft.AspNetCore.Http;
using Newtonsoft.Json.Linq;
using SwarmUI.Accounts;
using SwarmUI.Backends;
using SwarmUI.WebAPI;
using Host = SwarmUI.Core.Program;

namespace Synthetic;
public static class Harness
{
    private static int checks;
    private static void Check(bool condition, string name)
    { checks++; if (!condition) throw new Exception(name); }
    private static DefaultHttpContext Context()
    {
        var c = new DefaultHttpContext();
        c.Connection.RemoteIpAddress = IPAddress.Loopback;
        c.Connection.LocalIpAddress = IPAddress.Loopback;
        c.Request.Host = new HostString("localhost", 7801);
        c.Request.Method = "POST";
        return c;
    }
    private static Session Session() => new() { User = new() { Granted = new() {
        Permissions.ReadServerSettings, Permissions.ReadServerInfoPanels, Permissions.ViewBackendsList } } };
    private static readonly string Input = "{\"nonce\":\"cccccccccccccccccccccccccccccccc\"}";
    private static async Task Reject(DefaultHttpContext c, Session? session = null, string? input = null)
    {
        var result = await InventoryApi.CollectiGenReadOnlyInventory(c, session ?? Session(), JObject.Parse(input ?? Input));
        Check(c.Response.StatusCode >= 400 && result.ToString().Contains("error") &&
            !result.ToString().Contains("server_id"), "Reject without partial inventory");
    }
    public static async Task Main()
    {
        var extension = new CollectiGenReadOnlyInventory();
        extension.PopulateMetadata(); extension.OnInit();
        Check(extension.Version == InventoryContract.Version && API.Handler?.Method.Name == "CollectiGenReadOnlyInventory"
            && API.Permission == Permissions.ReadServerSettings && !API.UserUpdate, "Permission-gated read-only registration");
        Host.Extensions.Extensions.Add(extension);
        Host.Backends.AllBackends[0] = new BackendHandler.BackendData();
        var c = Context();
        var valid = await InventoryApi.CollectiGenReadOnlyInventory(c, Session(), JObject.Parse(Input));
        using var doc = JsonDocument.Parse(valid.ToString());
        Check(c.Response.StatusCode == 200 && doc.RootElement.GetProperty("schema").GetString() == InventoryContract.Schema, "Valid endpoint");
        Check(doc.RootElement.GetProperty("process").GetProperty("pid").GetInt32() == Environment.ProcessId, "Own process only");
        Check(c.Response.Headers["Cache-Control"] == "no-store", "No response caching");
        c = Context(); c.Request.Method = "GET"; await Reject(c);
        foreach (var ip in new[] { "10.0.0.1", "0.0.0.0", "::", "::ffff:10.0.0.1" })
        { c = Context(); c.Connection.RemoteIpAddress = IPAddress.Parse(ip); await Reject(c); }
        c = Context(); c.Connection.LocalIpAddress = IPAddress.Any; await Reject(c);
        c = Context(); c.Connection.RemoteIpAddress = null; await Reject(c);
        c = Context(); c.Request.Host = new HostString("outside.example"); await Reject(c);
        foreach (var h in new[] { "Forwarded", "X-Forwarded-For", "X-Forwarded-Host", "X-Real-IP", "Origin" })
        { c = Context(); c.Request.Headers[h] = "synthetic"; await Reject(c); }
        foreach (var permission in new[] { Permissions.ReadServerSettings, Permissions.ReadServerInfoPanels, Permissions.ViewBackendsList })
        { var s = Session(); s.User.Granted.Remove(permission); await Reject(Context(), s); }
        foreach (var body in new[] { "{}", "{\"nonce\":123}", "{\"nonce\":\"x\"}",
            "{\"nonce\":\"CCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCC\"}", Input[..^1] + ",\"path\":\"secret\"}" })
            await Reject(Context(), input: body);
        c = Context(); c.Request.ContentLength = 4097; await Reject(c);
        Host.SettingsFilePath = "relative/settings";
        valid = await InventoryApi.CollectiGenReadOnlyInventory(Context(), Session(), JObject.Parse(Input));
        Check(JsonDocument.Parse(valid.ToString()).RootElement.GetProperty("paths").GetProperty("settings").GetProperty("value").ValueKind == JsonValueKind.Null, "Relative path is unknown");
        Host.SettingsFilePath = "D:/synthetic/settings";
        extension.ExtensionName = "bad\nreport"; await Reject(Context()); extension.ExtensionName = "Synthetic";
        for (int i = 1; i <= 64; i++) Host.Extensions.Extensions.Add(new CollectiGenReadOnlyInventory());
        await Reject(Context()); Host.Extensions.Extensions.RemoveRange(1, 64);
        for (int i = 1; i <= 64; i++) Host.Backends.AllBackends[i] = new BackendHandler.BackendData { ID = i };
        await Reject(Context()); Host.Backends.AllBackends.Clear();
        Host.Backends.AllBackends[0] = new BackendHandler.BackendData();
        // Direct real serializer tests exercise output caps with otherwise bounded records.
        Host.Backends.AllBackends[0].AbstractBackend.OnTypeRead = () => Host.Extensions.Extensions.Add(new CollectiGenReadOnlyInventory());
        await Reject(Context());
        Host.Extensions.Extensions.RemoveRange(1, Host.Extensions.Extensions.Count - 1);
        Host.Backends.AllBackends[0].AbstractBackend.OnTypeRead = () => Host.Backends.AllBackends[1] = new BackendHandler.BackendData { ID = 1 };
        await Reject(Context());
        Host.Backends.AllBackends.Clear();
        Host.Backends.AllBackends[0] = new BackendHandler.BackendData();
        var paths = new Dictionary<string, InventoryContract.PathFact> { ["data"] = new("D:/data"), ["settings"] = new(null), ["backends"] = new(null) };
        var guid = Guid.NewGuid();
        var ext = Enumerable.Range(0, 64).Select(i => new InventoryContract.ExtensionFact(i + new string('x', 250), new string('v', 256), guid.ToString())).ToArray();
        var backs = Enumerable.Range(0, 64).Select(i => new InventoryContract.BackendFact(i, new string('t', 256), new string('s', 256), true, guid.ToString())).ToArray();
        try { InventoryContract.Serialize(new string('c', 32), guid, 1, DateTimeOffset.UtcNow.AddHours(-1), DateTimeOffset.UtcNow, paths, ext, backs); Check(false, "Byte cap"); }
        catch (ArgumentException) { Check(true, "Byte cap"); }
        c = Context(); c.Connection.RemoteIpAddress = IPAddress.Parse("::ffff:127.0.0.1");
        valid = await InventoryApi.CollectiGenReadOnlyInventory(c, Session(), JObject.Parse(Input));
        Check(c.Response.StatusCode == 200, "IPv4-mapped loopback");
        Console.WriteLine(JsonSerializer.Serialize(new { validation = "synthetic-public-api-stubs-only", checks,
            actual_swarm_abi = "not qualified", inventory = JsonSerializer.Deserialize<JsonElement>(valid.ToString()) }));
    }
}
