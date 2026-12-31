use std::collections::HashMap;
use std::sync::Arc;
use std::time::{Duration, Instant};

use tokio::task::JoinHandle;
use zenoh::{Result, Session as ZSession, config::Locator};

pub use zenoh::{Config, config::ZenohId};

use crate::discovery::Discovery;
use crate::wire::{ClusterKey, OtherVersions};

pub mod discovery;
pub mod membership;
pub mod swarm;
pub mod wire;

pub fn is_valid_zid(identity: &str) -> bool {
    let mut iter = identity.chars();
    iter.next()
        .is_some_and(|c| ('1'..='9').contains(&c) || ('a'..='f').contains(&c))
        && iter.all(|c| ('0'..='9').contains(&c) || ('a'..='f').contains(&c))
        && identity.len() <= 32
}

pub fn cfg(identity: &str, listen_port: u16) -> Result<zenoh::Config> {
    assert!(is_valid_zid(identity));
    assert!(identity.len() <= 32);
    assert!(listen_port != 0, "must used defined listen port");
    let mut cfg = zenoh::Config::default();
    // todo: cleanup
    cfg.insert_json5("id", &format!("\"{identity}\""))?;
    cfg.insert_json5("mode", "\"router\"")?;
    cfg.insert_json5("listen/endpoints", &format!("[\"tcp/[::]:{listen_port}\"]"))?;
    cfg.insert_json5("scouting/multicast/enabled", "false")?;
    cfg.insert_json5("scouting/multicast/autoconnect", "[]")?;
    cfg.insert_json5("scouting/gossip/multihop", "true")?;
    cfg.insert_json5("adminspace/enabled", "true")?;
    //cfg.insert_json5("transport/link/tx/batch_size", "9216")?;
    cfg.insert_json5("transport/link/rx/buffer_size", "16777216")?;
    // How long a silent connection is kept (see `membership::LEASE`)
    cfg.insert_json5(
        "transport/link/tx/lease",
        &membership::LEASE.as_millis().to_string(),
    )?;
    //cfg.insert_json5("timestamping/enabled", "true")?;
    Ok(cfg)
}

/// Decides which side of a pair connects. The one with the greater zid dials, so two nodes
/// don't dial each other at once. But it may never hear our address: a switch that snoops
/// multicast stops passing Hellos on to a node a few minutes after it joined the group, when
/// no router on the network asks who is in it. We still get its answers to our own Hellos, so
/// after a few of those in a row (one a second) we dial anyway. zenoh ignores the dial if the
/// two are connected by then.
struct Dialler {
    ours: ZenohId,
    answers: HashMap<ZenohId, (u32, Instant)>,
}

impl Dialler {
    const ANSWERS_BEFORE_DIALLING: u32 = 5;
    const IN_A_ROW: Duration = Duration::from_secs(4);

    fn new(ours: ZenohId) -> Self {
        Self {
            ours,
            answers: HashMap::new(),
        }
    }

    fn should_dial(&mut self, peer: ZenohId, now: Instant) -> bool {
        if peer <= self.ours {
            return true;
        }
        self.answers
            .retain(|_, (_, last)| now.duration_since(*last) < Self::IN_A_ROW);
        let (count, last) = self.answers.entry(peer).or_insert((0, now));
        *count = count.saturating_add(1);
        *last = now;
        *count > Self::ANSWERS_BEFORE_DIALLING
    }
}

/// Opens this node's session. It connects only to nodes with the same `namespace`,
/// `wire_version` (exo's WIRE_VERSION) and `build_id`: see `wire`. Exos from before wire
/// versions are recognised under `namespace`, and under `pre_gate_namespace` if given.
pub async fn open(
    cfg: zenoh::Config,
    namespace: &str,
    wire_version: u16,
    build_id: &str,
    pre_gate_namespace: Option<&str>,
    listen_port: u16,
    discovery_service_port: u16,
) -> Result<Session> {
    assert!(listen_port != 0, "must used defined listen port");
    let cluster = ClusterKey::new(namespace, wire_version, build_id, pre_gate_namespace);
    let other_versions = OtherVersions::default();
    let mut runtime = zenoh::internal::runtime::RuntimeBuilder::new(cfg)
        .build()
        .await?;
    let z = zenoh::session::init(runtime.clone().into()).await?;
    runtime.start().await?;
    let mut discovery = Discovery::new(
        z.zid(),
        cluster,
        other_versions.clone(),
        listen_port,
        discovery_service_port,
    )
    .await?;
    let _jh = Arc::new(AbortOnDrop(tokio::task::spawn(async move {
        let mut dialler = Dialler::new(runtime.zid().into());
        loop {
            let Ok(discovered) = discovery.next().await.inspect_err(|e| {
                log::warn!("discovery error {e}");
            }) else {
                continue;
            };

            if !dialler.should_dial(discovered.zid, Instant::now()) {
                log::debug!("leaving the dial to the peer with greater zid");
                continue;
            }

            let Ok(locator) =
                Locator::new("tcp", discovered.addr.to_string(), "").inspect_err(|e| {
                    log::warn!("failed to parse locator from addr: {e}");
                })
            else {
                continue;
            };

            // Don't wait for the connection here: a slow dial would stall discovery
            // (and look like this node stalling). zenoh ignores dials to a peer it is
            // already connecting to.
            let runtime = runtime.clone();
            tokio::task::spawn(async move {
                runtime
                    .connect_peer(&discovered.zid.into(), &[locator])
                    .await;
            });
        }
    })));
    Ok(Session {
        z,
        other_versions,
        _jh,
    })
}

struct AbortOnDrop(JoinHandle<()>);
impl Drop for AbortOnDrop {
    fn drop(&mut self) {
        self.0.abort();
    }
}

#[derive(Clone)]
pub struct Session {
    pub z: ZSession,
    /// Devices discovery hears in this namespace that can't join: another wire version or
    /// build, or an exo from before wire versions.
    pub other_versions: OtherVersions,
    _jh: Arc<AbortOnDrop>,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_lease_is_the_one_membership_times_from() {
        let cfg = cfg("1f", 52414).expect("config");
        // The setting zenoh's transport reads its lease from
        let lease = *cfg.transport().link().tx().lease();
        assert_eq!(
            u128::from(lease),
            membership::LEASE.as_millis(),
            "zenoh's lease, in ms"
        );
    }

    #[test]
    fn the_lesser_zid_dials_only_when_the_greater_one_does_not() {
        let [lesser, greater]: [ZenohId; 2] = ["1f", "2f"].map(|zid| zid.parse().expect("a zid"));
        let start = Instant::now();
        let at = |seconds| start + Duration::from_secs(seconds);

        assert!(Dialler::new(greater).should_dial(lesser, start));

        let mut dialler = Dialler::new(lesser);
        assert!((0..5).all(|second| !dialler.should_dial(greater, at(second))));
        assert!(dialler.should_dial(greater, at(5)));
        // After a silence the greater one gets its chance again
        assert!(!dialler.should_dial(greater, at(60)));
    }

    /// exo uses zenoh for pub/sub and liveliness only. A plugin marked required that fails to
    /// start makes zenoh panic, taking the whole node down, so none is configured.
    #[test]
    fn the_session_config_has_no_plugins() {
        let config = cfg("1234abcd", 52414).expect("a valid config");
        let plugins = config.get_json("plugins").expect("plugins is a config key");
        assert_eq!(plugins, "{}");
    }
}
