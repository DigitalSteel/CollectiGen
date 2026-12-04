using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Http;
using Newtonsoft.Json.Linq;
using SwarmUI.Accounts;
using SwarmUI.Core;
using SwarmUI.Utils;
using SwarmUI.WebAPI;
using HostProgram = SwarmUI.Core.Program;

namespace CollectiGen.SwarmInventory;

// Swarm's loader requires the extension class name to match this source filename.
public sealed class CollectiGenReadOnlyInventory : Extension
{
    // Upstream's default implementation probes Git. This extension does not.
    public override void PopulateMetadata() { Version = InventoryContract.Version; }

    public override void OnInit() => API.RegisterAPICall(
        (Func<HttpContext, Session, JObject, Task<JObject>>)InventoryApi.CollectiGenReadOnlyInventory,
        isUserUpdate: false, permission: Permissions.ReadServerSettings);
}

public static class InventoryApi
{
    private static JObject Unavailable(HttpContext context, int status)
    {
        context.Response.StatusCode = status;
        return JObject.Parse("{\"error\":\"Companion inventory unavailable.\"}");
    }

    public static Task<JObject> CollectiGenReadOnlyInventory(HttpContext context, Session session, JObject input)
    {
        try
        {
            context.Response.Headers["Cache-Control"] = "no-store";
            if (!HttpMethods.IsPost(context.Request.Method))
                return Task.FromResult(Unavailable(context, 405));
            if (!InventoryContract.AllowedPeer(context.Connection.RemoteIpAddress,
                    context.Connection.LocalIpAddress, context.Request.Host.Host, context.Request.Headers.Keys,
                    session.User.HasPermission(Permissions.ReadServerSettings),
                    session.User.HasPermission(Permissions.ReadServerInfoPanels),
                    session.User.HasPermission(Permissions.ViewBackendsList)))
                return Task.FromResult(Unavailable(context, 403));
            // Swarm's reflector removes session_id before injecting this object.
            var fields = input.Properties().Take(2).ToArray();
            if (context.Request.ContentLength > 4096 || fields.Length != 1 || fields[0].Name != "nonce" ||
                fields[0].Value.Type != JTokenType.String || !InventoryContract.ValidNonce((string?)fields[0].Value))
                return Task.FromResult(Unavailable(context, 400));
            string nonce = (string?)fields[0].Value ?? throw new ArgumentException();
            var extensions = HostProgram.Extensions.Extensions.Take(InventoryContract.MaxItems + 1).ToArray();
            var backends = HostProgram.Backends.AllBackends.Take(InventoryContract.MaxItems + 1).ToArray();
            if (extensions.Length > InventoryContract.MaxItems || backends.Length > InventoryContract.MaxItems)
                return Task.FromResult(Unavailable(context, 503));
            static InventoryContract.PathFact PathFact(string value)
            {
                // Relative fields do not prove their original resolution base.
                if (string.IsNullOrWhiteSpace(value) || !Path.IsPathFullyQualified(value)) return new(null);
                return new(InventoryContract.Text(Path.GetFullPath(value), 2048));
            }
            var paths = new Dictionary<string, InventoryContract.PathFact> {
                ["data"] = PathFact(HostProgram.DataDir),
                ["settings"] = PathFact(HostProgram.SettingsFilePath),
                ["backends"] = PathFact(HostProgram.Backends.SaveFilePath)
            };
            var extensionFacts = extensions.Select(e => new InventoryContract.ExtensionFact(
                InventoryContract.Text(e.ExtensionName),
                string.IsNullOrWhiteSpace(e.Version) || e.Version == "(Unset)" ? null : InventoryContract.Text(e.Version),
                InventoryContract.ModuleId(e.GetType().Assembly.ManifestModule.ModuleVersionId))).ToArray();
            var backendFacts = backends.Select(pair => {
                var b = pair.Value.AbstractBackend;
                return new InventoryContract.BackendFact(pair.Value.ID,
                    InventoryContract.Text(b.HandlerTypeData.ID), InventoryContract.Text(b.Status.ToString()),
                    b.IsEnabled, InventoryContract.ModuleId(b.GetType().Assembly.ManifestModule.ModuleVersionId));
            }).ToArray();
            // No partial snapshot if collection membership changed during projection.
            if (!extensions.SequenceEqual(HostProgram.Extensions.Extensions.Take(InventoryContract.MaxItems + 1)) ||
                !backends.OrderBy(p => p.Key).SequenceEqual(HostProgram.Backends.AllBackends
                    .Take(InventoryContract.MaxItems + 1).OrderBy(p => p.Key)))
                return Task.FromResult(Unavailable(context, 503));
            using var process = Process.GetCurrentProcess();
            string json = InventoryContract.Serialize(nonce, Utilities.LoopPreventionID, Environment.ProcessId,
                new DateTimeOffset(process.StartTime.ToUniversalTime()), DateTimeOffset.UtcNow,
                paths, extensionFacts, backendFacts);
            return Task.FromResult(JObject.Parse(json));
        }
        catch (Exception)
        {
            // Never include errors, configuration contents or partial evidence.
            return Task.FromResult(Unavailable(context, 503));
        }
    }
}
