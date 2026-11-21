using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Net;
using System.Text;
using System.Text.Json;

namespace CollectiGen.SwarmInventory;

// Pure bounded projection. No filesystem, subprocess, network or configuration access.
public static class InventoryContract
{
    public const string Schema = "collectigen.swarm.inventory.v1";
    public const string Version = "0.1.0";
    public const string ApiPin = "d8be0f949b602495616d15574b7b8a9504e4b711";
    public const int MaxBytes = 65536, MaxItems = 64;

    public sealed record PathFact(string? value, string provenance = "effective-public-runtime-field");
    public sealed record ExtensionFact(string name, string? reported_version, string module_id);
    public sealed record BackendFact(int id, string type, string status, bool enabled, string module_id,
        string? native_version = null);

    public static string Text(string value, int max = 256)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length > max || value.Any(c =>
                char.IsControl(c) || char.GetUnicodeCategory(c) is UnicodeCategory.Format
                or UnicodeCategory.Surrogate or UnicodeCategory.OtherNotAssigned or UnicodeCategory.PrivateUse))
            throw new ArgumentException("Unsupported inventory string.");
        return value;
    }

    public static string ModuleId(Guid value)
    {
        if (value == Guid.Empty) throw new ArgumentException("Unavailable module identity.");
        return value.ToString();
    }

    public static bool AllowedPeer(IPAddress? remote, IPAddress? local, string host,
        IEnumerable<string> headers, bool settings, bool serverInfo, bool backends)
    {
        static bool Loopback(IPAddress? ip) => ip is not null &&
            IPAddress.IsLoopback(ip.IsIPv4MappedToIPv6 ? ip.MapToIPv4() : ip);
        bool hostLocal = host.Equals("localhost", StringComparison.OrdinalIgnoreCase) ||
            (IPAddress.TryParse(host.Trim('[', ']'), out var address) && Loopback(address));
        return settings && serverInfo && backends && Loopback(remote) && Loopback(local) && hostLocal &&
            !headers.Any(h => h.Equals("Origin", StringComparison.OrdinalIgnoreCase) ||
                h.Equals("Forwarded", StringComparison.OrdinalIgnoreCase) ||
                h.StartsWith("X-Forwarded-", StringComparison.OrdinalIgnoreCase) ||
                h.Equals("X-Real-IP", StringComparison.OrdinalIgnoreCase));
    }

    public static bool ValidNonce(string? nonce) => nonce is { Length: 32 } &&
        nonce.All(c => c is >= '0' and <= '9' or >= 'a' and <= 'f');

    public static string Serialize(string nonce, Guid server, int pid, DateTimeOffset started,
        DateTimeOffset captured, Dictionary<string, PathFact> paths,
        IReadOnlyList<ExtensionFact> extensions, IReadOnlyList<BackendFact> backends)
    {
        if (!ValidNonce(nonce) || server == Guid.Empty || pid < 1 || started > captured ||
            started.Offset != TimeSpan.Zero || captured.Offset != TimeSpan.Zero ||
            extensions.Count > MaxItems || backends.Count > MaxItems ||
            !paths.Keys.Order().SequenceEqual(new[] { "backends", "data", "settings" }))
            throw new ArgumentException("Unsupported inventory.");
        foreach (var p in paths.Values)
        {
            if (p.provenance != "effective-public-runtime-field") throw new ArgumentException();
            if (p.value is not null && !System.IO.Path.IsPathFullyQualified(Text(p.value, 2048)))
                throw new ArgumentException("Effective path is not absolute.");
        }
        foreach (var e in extensions)
        {
            Text(e.name);
            if (e.reported_version is not null) Text(e.reported_version);
            if (ModuleId(Guid.Parse(e.module_id)) != e.module_id) throw new ArgumentException();
        }
        foreach (var b in backends)
        {
            if (b.id < 0 || b.native_version is not null) throw new ArgumentException();
            Text(b.type); Text(b.status);
            if (ModuleId(Guid.Parse(b.module_id)) != b.module_id) throw new ArgumentException();
        }
        if (extensions.Select(e => (e.name, e.module_id)).Distinct().Count() != extensions.Count ||
            backends.Select(b => b.id).Distinct().Count() != backends.Count) throw new ArgumentException();
        var json = JsonSerializer.Serialize(new {
            schema = Schema, companion_version = Version, api_pin = ApiPin, nonce,
            server_id = server.ToString(), captured_at = captured.ToString("O"),
            process = new { pid, started_at = started.ToString("O") }, paths, extensions, backends,
            source_identity = (string?)null
        });
        if (Encoding.UTF8.GetByteCount(json) > MaxBytes) throw new ArgumentException("Inventory exceeds byte cap.");
        return json;
    }
}
