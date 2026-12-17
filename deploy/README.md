[HealOps](../README.md)

# Run the simulator as a Kubernetes Job

This optional exercise uses Docker, kind and kubectl on a local Linux machine. Run the commands from the repository root. Create a fresh disposable cluster named healops-lab. If that name already exists, stop and use a different name throughout.

```bash
docker build -t healops-demo:local .
docker run --rm --read-only --network none healops-demo:local
kind create cluster --name healops-lab
kind load docker-image healops-demo:local --name healops-lab
kubectl --context kind-healops-lab apply -f deploy/job.yaml
kubectl --context kind-healops-lab wait --for=condition=complete job/healops-demo --timeout=120s
kubectl --context kind-healops-lab logs job/healops-demo
```

The expected summary is three simulated effects. A Job runs to completion. A Deployment would keep trying to restart the finished simulation. The local image contains the rule engine and sample events only. It needs neither the Docker socket nor Kubernetes API credentials.

**Troubleshooting exercise.** If the image is absent on the node, inspect pod events and compare the exact image and tag with the local load command. With pull policy Never the kubelet cannot fetch a remote replacement. If the Job finishes but the application outcome says ESCALATED, explain the difference between process completion and the simulated incident outcome.

Remove only the disposable cluster you created for this exercise when finished, using `kind delete cluster --name healops-lab`. For a shared environment use an approved digest and separate deployment review. The Docker and cluster steps are optional and have not been run in this package’s test environment.
