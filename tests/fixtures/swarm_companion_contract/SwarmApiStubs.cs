// SYNTHETIC PUBLIC API SHAPES ONLY. Not Swarm assemblies or ABI qualification.
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json.Nodes;

namespace Newtonsoft.Json.Linq
{
    public enum JTokenType { String, Other }
    public class JToken(JsonNode? value)
    {
        public JTokenType Type => value is JsonValue v && v.TryGetValue<string>(out _) ? JTokenType.String : JTokenType.Other;
        public static explicit operator string?(JToken token) => token.Type == JTokenType.String ? token.Value() : null;
        private string? Value() => value!.GetValue<string>();
    }
    public record JProperty(string Name, JToken Value);
    public class JObject(JsonObject value)
    {
        public static JObject Parse(string json) => new(JsonNode.Parse(json)!.AsObject());
        public IEnumerable<JProperty> Properties() => value.Select(p => new JProperty(p.Key, new JToken(p.Value)));
        public override string ToString() => value.ToJsonString();
    }
}
namespace SwarmUI.Accounts
{
    public record PermInfo(string Id);
    public static class Permissions
    {
        public static PermInfo ReadServerSettings = new("settings"), ReadServerInfoPanels = new("info"), ViewBackendsList = new("backends");
    }
    public class User
    {
        public HashSet<PermInfo> Granted = new();
        public bool HasPermission(PermInfo info) => Granted.Contains(info);
    }
    public class Session { public User User = new(); }
}
namespace SwarmUI.WebAPI
{
    public static class API
    {
        public static Delegate? Handler;
        public static bool UserUpdate;
        public static SwarmUI.Accounts.PermInfo? Permission;
        public static void RegisterAPICall(Delegate method, bool isUserUpdate = false, SwarmUI.Accounts.PermInfo? permission = null)
        { Handler = method; UserUpdate = isUserUpdate; Permission = permission; }
    }
}
namespace SwarmUI.Core
{
    public abstract class Extension
    {
        public string ExtensionName = "Synthetic", Version = "(Unset)";
        public virtual void PopulateMetadata() { throw new Exception("Must not call default metadata probing."); }
        public virtual void OnInit() { }
    }
    public class ExtensionsManager { public List<Extension> Extensions = new(); }
    public static class Program
    {
        public static string DataDir = "D:/synthetic/data", SettingsFilePath = "D:/synthetic/settings";
        public static ExtensionsManager Extensions = new();
        public static SwarmUI.Backends.BackendHandler Backends = new();
    }
}
namespace SwarmUI.Backends
{
    public enum BackendStatus { RUNNING }
    public class AbstractBackend
    {
        public Action? OnTypeRead;
        public BackendHandler.BackendType HandlerTypeData { get { OnTypeRead?.Invoke(); return new(); } }
        public BackendStatus Status = BackendStatus.RUNNING;
        public bool IsEnabled = true;
    }
    public class BackendHandler
    {
        public class BackendType { public string ID = "synthetic"; }
        public class BackendData { public int ID; public AbstractBackend AbstractBackend = new(); }
        public ConcurrentDictionary<int, BackendData> AllBackends = new();
        public string SaveFilePath = "D:/synthetic/backends";
    }
}
namespace SwarmUI.Utils
{
    public static class Utilities { public static Guid LoopPreventionID = Guid.Parse("eb87b951-6cd0-49fc-ae52-a4bf9b0883a1"); }
}
