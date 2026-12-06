# Kubernetes Pod & Cluster Triage Shell Snippets (.sh)


## CrashLoopBackOff & OOMKilled Diagnostics

```bash
#!/usr/bin/env bash
# Required tools: kubectl, jq, column

# 1. Cluster-wide triage: all restarting, CrashLoopBackOff, or OOMKilled containers (incl. initContainers)
kubectl get pods -A -o json | jq -r '
  .items[]
  | .metadata.namespace as $ns
  | .metadata.name as $pod
  | ((.status.containerStatuses // []) + (.status.initContainerStatuses // []))[]
  | select(.restartCount > 0 or .state.waiting.reason == "CrashLoopBackOff" or .lastState.terminated.reason == "OOMKilled")
  | [
      $ns,
      $pod,
      .name,
      .restartCount,
      (.state.waiting.reason // .state.terminated.reason // "Running"),
      (.lastState.terminated.reason // "-"),
      (.lastState.terminated.exitCode // "-"),
      (.lastState.terminated.finishedAt // "-")
    ]
  | @tsv' | column -t

# 2. Inspect single pod QoS, memory/CPU limits, and termination exit codes (Exit 137=SIGKILL/OOM, 143=SIGTERM, 1=AppError)
NS="default" POD="my-pod"
kubectl get pod "$POD" -n "$NS" -o json | jq '
  . as $pod
  | {
      pod: $pod.metadata.name,
      node: $pod.spec.nodeName,
      qos: $pod.status.qosClass,
      initContainers: [
        ($pod.spec.initContainers // [])[] as $ic
        | ($pod.status.initContainerStatuses // [] | map(select(.name == $ic.name)) | .[0]) as $is
        | {
            name: $ic.name,
            restarts: ($is.restartCount // 0),
            state: ($is.state | keys[0]),
            lastReason: ($is.lastState.terminated.reason // "-"),
            exitCode: ($is.lastState.terminated.exitCode // "-")
          }
      ],
      containers: [
        $pod.spec.containers[] as $c
        | ($pod.status.containerStatuses // [] | map(select(.name == $c.name)) | .[0]) as $cs
        | {
            name: $c.name,
            requests: $c.resources.requests,
            limits: $c.resources.limits,
            restarts: ($cs.restartCount // 0),
            waitingReason: ($cs.state.waiting.reason // "-"),
            lastReason: ($cs.lastState.terminated.reason // "-"),
            exitCode: ($cs.lastState.terminated.exitCode // "-"),
            lastFinished: ($cs.lastState.terminated.finishedAt // "-")
          }
      ]
    }'

# 3. Fetch logs from the crashed previous container instance (plus current logs if flapping)
CONTAINER="app"
kubectl logs "$POD" -n "$NS" -c "$CONTAINER" --previous --tail=200 --timestamps
kubectl logs "$POD" -n "$NS" -c "$CONTAINER" --tail=50 --timestamps

# 4. Tail logs across all pods for a label selector (handles CrashLooping pods cleanly)
LABEL="app=payments-api"
kubectl logs -n "$NS" -l "$LABEL" --all-containers=true --previous --tail=100 --prefix=true 2>/dev/null || \
  kubectl logs -n "$NS" -l "$LABEL" --all-containers=true --tail=100 --prefix=true

# 5. Find pods terminated with Exit Code 137 (SIGKILL / OOMKilled) or 139 (SIGSEGV) across cluster
kubectl get pods -A -o json | jq -r '
  .items[]
  | .metadata.namespace as $ns
  | .metadata.name as $pod
  | .status.containerStatuses[]?
  | select(.lastState.terminated.exitCode == 137 or .lastState.terminated.exitCode == 139)
  | [$ns, $pod, .name, .lastState.terminated.exitCode, .lastState.terminated.reason, .lastState.terminated.finishedAt]
  | @tsv' | column -t

# 6. Check Pod status conditions & OOM events on the host node
NODE=$(kubectl get pod "$POD" -n "$NS" -o jsonpath='{.spec.nodeName}')
kubectl get events -A --field-selector "involvedObject.name=$NODE,reason=OOMKilling" --sort-by='.metadata.creationTimestamp'
```

## Pod Networking, DNS & Service Endpoint Checks

```bash
#!/usr/bin/env bash
NS="default" SVC="my-service" POD="my-pod"

# 1. Inspect Service ports, targetPorts, selectors, and EndpointSlice readiness
kubectl get svc "$SVC" -n "$NS" -o wide
kubectl get endpoints "$SVC" -n "$NS" -o json | jq '{
  service: .metadata.name,
  readyAddresses: [.subsets[]?.addresses[]? | {ip, target: .targetRef.name, node: .nodeName}],
  notReadyAddresses: [.subsets[]?.notReadyAddresses[]? | {ip, target: .targetRef.name, node: .nodeName}],
  ports: [.subsets[]?.ports[]? | {name, port, protocol}]
}'
kubectl get endpointslices -n "$NS" -l "kubernetes.io/service-name=$SVC" -o json | jq '
  .items[] | {slice: .metadata.name, addressType, ports, endpoints: [.endpoints[] | {addresses, conditions, target: .targetRef.name}]}'

# 2. Verify Service selector actually matches Running/Ready pods in the namespace
SEL=$(kubectl get svc "$SVC" -n "$NS" -o json | jq -r '(.spec.selector // {}) | to_entries | map("\(.key)=\(.value)") | join(",")')
echo "Selector: $SEL"
kubectl get pods -n "$NS" -l "$SEL" -o wide --show-labels

# 3. Detect Services with zero ready endpoints (broken selectors, failing readinessProbes, or scaled-to-zero deployments)
kubectl get endpoints -A -o json | jq -r '
  .items[]
  | select(.metadata.name != "kubernetes")
  | select((.subsets // []) | map(.addresses // []) | add | length == 0)
  | [.metadata.namespace, .metadata.name, ((.subsets // []) | map(.notReadyAddresses // []) | add | length)]
  | @tsv' | column -t

# 4. CoreDNS health, config, and error logs
kubectl get pods -n kube-system -l k8s-app=kube-dns -o wide
kubectl get cm coredns -n kube-system -o yaml
kubectl logs -n kube-system -l k8s-app=kube-dns --tail=100 --prefix=true | grep -iE 'error|fail|timeout|refused|servfail'

# 5. DNS lookup & TCP connectivity probe from inside a target Pod (no curl/dig required)
kubectl exec -n "$NS" "$POD" -- sh -c '
  cat /etc/resolv.conf
  getent hosts kubernetes.default.svc.cluster.local || nslookup kubernetes.default.svc.cluster.local
'
# Bash /dev/tcp probe from pod with bash:
TARGET_HOST="${SVC}.${NS}.svc.cluster.local" TARGET_PORT=80
kubectl exec -n "$NS" "$POD" -- bash -c "timeout 3 bash -c '</dev/tcp/${TARGET_HOST}/${TARGET_PORT}' && echo OPEN || echo CLOSED"

# 6. Ephemeral DNS + HTTP/TCP test pod when target container has no shell/tools
kubectl run net-triage-"$RANDOM" -n "$NS" --rm -i --restart=Never --image=nicolaka/netshoot -- bash -c "
  dig +short ${SVC}.${NS}.svc.cluster.local
  curl -svI --connect-timeout 3 http://${SVC}.${NS}.svc.cluster.local:80/
"

# 7. Check NetworkPolicies affecting a specific Pod (lists all policies in namespace + matching selectors)
POD_LABELS=$(kubectl get pod "$POD" -n "$NS" -o json | jq -c '.metadata.labels')
kubectl get networkpolicy -n "$NS" -o json | jq --argjson labels "$POD_LABELS" '
  .items[]
  | {
      policy: .metadata.name,
      podSelector: .spec.podSelector,
      policyTypes: .spec.policyTypes,
      ingressRules: (.spec.ingress | length // 0),
      egressRules: (.spec.egress | length // 0),
      podLabels: $labels
    }'
```

## Node Pressure, Scheduling & Pending Pod Triage

```bash
#!/usr/bin/env bash
NS="default" POD="pending-pod"

# 1. List all Pending pods with exact FailedScheduling / condition messages
kubectl get pods -A --field-selector=status.phase=Pending -o json | jq -r '
  .items[]
  | [
      .metadata.namespace,
      .metadata.name,
      (.metadata.creationTimestamp // "-"),
      ((.status.conditions // [])[]? | select(.type=="PodScheduled") | "\(.reason // "-"): \(.message // "-")")
    ]
  | @tsv' | column -t -s $'\t'

# 2. Check all Nodes for unhealthy conditions (NotReady, MemoryPressure, DiskPressure, PIDPressure, NetworkUnavailable)
kubectl get nodes -o json | jq -r '
  .items[]
  | .metadata.name as $node
  | .status.conditions[]
  | select((.type == "Ready" and .status != "True") or (.type != "Ready" and .status != "False"))
  | [$node, .type, .status, (.reason // "-"), (.message // "-")]
  | @tsv' | column -t -s $'\t'

# 3. Node taints vs Pending Pod tolerations, nodeSelector, and affinity
kubectl get nodes -o json | jq -r '
  .items[] | [.metadata.name, (.spec.unschedulable // false | tostring), ([.spec.taints[]? | "\(.key)=\(.value // ""):\(.effect)"] | join(","))] | @tsv' | column -t
kubectl get pod "$POD" -n "$NS" -o json | jq '{
  nodeSelector: .spec.nodeSelector,
  tolerations: .spec.tolerations,
  affinity: .spec.affinity,
  topologySpreadConstraints: .spec.topologySpreadConstraints
}'

# 4. Node allocatable capacity vs requested CPU/Memory summary
for n in $(kubectl get nodes -o jsonpath='{.items[*].metadata.name}'); do
  echo "=== NODE: $n ==="
  kubectl describe node "$n" | awk '/Allocated resources:/,/Events:/' | head -n 12
done

# 5. Find Evicted / Failed pods across cluster (often caused by EphemeralStorage / DiskPressure / NodeOOM)
kubectl get pods -A -o json | jq -r '
  .items[]
  | select(.status.phase == "Failed" or .status.reason == "Evicted")
  | [.metadata.namespace, .metadata.name, (.status.reason // "-"), (.status.message // "-")]
  | @tsv' | column -t -s $'\t'

# 6. Check PodDisruptionBudgets (PDBs) blocking node drains or voluntary evictions (DISRUPTIONS ALLOWED == 0)
kubectl get pdb -A -o json | jq -r '
  .items[]
  | select(.status.disruptionsAllowed == 0)
  | [.metadata.namespace, .metadata.name, .status.currentHealthy, .status.desiredHealthy, .status.disruptionsAllowed]
  | @tsv' | column -t

# 7. Find Unbound PVCs blocking pod scheduling
kubectl get pvc -A -o json | jq -r '
  .items[]
  | select(.status.phase != "Bound")
  | [.metadata.namespace, .metadata.name, .status.phase, (.spec.storageClassName // "-"), (.spec.resources.requests.storage // "-")]
  | @tsv' | column -t
```

## Recent Warning Events & Rollout Diff Helpers

```bash
#!/usr/bin/env bash
NS="default" DEPLOY="my-app" POD="my-pod"

# 1. Recent cluster-wide Warning events sorted accurately (handles both lastTimestamp and eventTime)
kubectl get events -A --field-selector type=Warning -o json | jq -r '
  .items
  | sort_by(.lastTimestamp // .eventTime // .metadata.creationTimestamp)
  | .[-50:][]
  | [(.lastTimestamp // .eventTime // .metadata.creationTimestamp), .metadata.namespace, .involvedObject.kind, .involvedObject.name, .reason, .count, .message]
  | @tsv' | column -t -s $'\t'

# 2. All events (Normal + Warning) scoped to a single Pod or Deployment
kubectl get events -n "$NS" --field-selector "involvedObject.name=$POD" \
  --sort-by='.metadata.creationTimestamp' -o custom-columns='TIME:.lastTimestamp,TYPE:.type,REASON:.reason,COUNT:.count,MSG:.message'

# 3. Check Deployment rollout status, conditions, and ReplicaSet ownership
kubectl rollout status deployment/"$DEPLOY" -n "$NS" --timeout=10s
kubectl get deploy "$DEPLOY" -n "$NS" -o json | jq '{
  replicas: .status.replicas,
  updated: .status.updatedReplicas,
  ready: .status.readyReplicas,
  unavailable: .status.unavailableReplicas,
  conditions: .status.conditions
}'
kubectl get rs -n "$NS" -l "$(kubectl get deploy "$DEPLOY" -n "$NS" -o json | jq -r '.spec.selector.matchLabels | to_entries | map("\(.key)=\(.value)") | join(",")')" -o wide

# 4. View rollout history & diff two revisions side-by-side
kubectl rollout history deployment/"$DEPLOY" -n "$NS"
REV_OLD=4 REV_NEW=5
diff -u \
  <(kubectl rollout history deployment/"$DEPLOY" -n "$NS" --revision="$REV_OLD") \
  <(kubectl rollout history deployment/"$DEPLOY" -n "$NS" --revision="$REV_NEW")

# 5. Diff ReplicaSet pod templates directly (full JSON spec diff: env vars, probes, resources, args)
RS_OLD=$(kubectl get rs -n "$NS" -o json | jq -r --arg d "$DEPLOY" --arg r "$REV_OLD" '.items[] | select(.metadata.ownerReferences[]?.name == $d and .metadata.annotations["deployment.kubernetes.io/revision"] == $r) | .metadata.name')
RS_NEW=$(kubectl get rs -n "$NS" -o json | jq -r --arg d "$DEPLOY" --arg r "$REV_NEW" '.items[] | select(.metadata.ownerReferences[]?.name == $d and .metadata.annotations["deployment.kubernetes.io/revision"] == $r) | .metadata.name')
diff -u \
  <(kubectl get rs "$RS_OLD" -n "$NS" -o json | jq '.spec.template.spec') \
  <(kubectl get rs "$RS_NEW" -n "$NS" -o json | jq '.spec.template.spec')

# 6. Quick image-tag & pod-template-hash drift check across Deployment vs Running Pods
kubectl get pods -n "$NS" -l "app=$DEPLOY" -o json | jq -r '
  .items[]
  | [.metadata.name, (.metadata.labels["pod-template-hash"] // "-"), .status.phase, ([.spec.containers[] | "\(.name)=\(.image)"] | join(","))]
  | @tsv' | column -t

# 7. Safe rollout undo (dry-run preview first)
kubectl rollout undo deployment/"$DEPLOY" -n "$NS" --dry-run=server
# kubectl rollout undo deployment/"$DEPLOY" -n "$NS" --to-revision="$REV_OLD"
```

## Ephemeral Debug Container & Resource Usage Snippets

```bash
#!/usr/bin/env bash
NS="default" POD="my-pod" CONTAINER="app" NODE="worker-01"

# 1. Attach an ephemeral debug container sharing the target container's PID & network namespace (distroless-safe)
kubectl debug -it "$POD" -n "$NS" \
  --image=nicolaka/netshoot \
  --target="$CONTAINER" \
  --profile=netadmin \
  -- bash

# 2. Copy a crashing pod with overridden command/entrypoint (leaves original pod untouched, bypasses CrashLoopBackOff)
kubectl debug "$POD" -n "$NS" -it \
  --copy-to="${POD}-debug" \
  --container="$CONTAINER" \
  --share-processes \
  -- sleep 3600

# 3. Debug a Node directly via privileged host-namespace container (inspect kubelet, containerd, dmesg, disks)
kubectl debug "node/$NODE" -it --image=ubuntu -- chroot /host bash -c '
  echo "--- Kernel OOM / I/O errors ---"
  dmesg -T | grep -iE "oom|killed process|i/o error|ext4-fs error" | tail -n 20
  echo "--- Disk & Inode usage ---"
  df -h / /var/lib/kubelet /var/lib/containerd
  df -i /var/lib/kubelet
  echo "--- Kubelet status ---"
  systemctl status kubelet --no-pager -n 15
'

# 4. Live CPU & Memory usage sorted descending (requires metrics-server)
kubectl top nodes --sort-by=memory
kubectl top pods -A --sort-by=memory | head -n 25
kubectl top pods -n "$NS" --containers --sort-by=cpu

# 5. Compare live memory usage vs configured limits for pods in a namespace
paste \
  <(kubectl top pods -n "$NS" --no-headers | sort -k1,1) \
  <(kubectl get pods -n "$NS" -o json | jq -r '.items | sort_by(.metadata.name)[] | [.metadata.name, ([.spec.containers[].resources.requests.memory // "none"] | join(",")), ([.spec.containers[].resources.limits.memory // "none"] | join(","))] | @tsv') \
  | column -t

# 6. Find pods with BestEffort QoS (missing both CPU & memory requests/limits — first to be OOM-evicted)
kubectl get pods -A -o json | jq -r '
  .items[]
  | select(.status.qosClass == "BestEffort")
  | [.metadata.namespace, .metadata.name, .status.phase, (.spec.nodeName // "-")]
  | @tsv' | column -t

# 7. Inspect open sockets, file descriptors, and cgroup memory pressure inside a target container/debug shell
kubectl debug -it "$POD" -n "$NS" --image=busybox --target="$CONTAINER" -- sh -c '
  ps aux
  TARGET_PID=$(pgrep -n -f . || echo 1)
  cat /proc/${TARGET_PID}/limits
  ls -1 /proc/${TARGET_PID}/fd 2>/dev/null | wc -l
  cat /sys/fs/cgroup/memory.current 2>/dev/null || cat /sys/fs/cgroup/memory/memory.usage_in_bytes 2>/dev/null
'
```
