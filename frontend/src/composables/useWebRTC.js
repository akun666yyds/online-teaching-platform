/** 浏览器原生 WebRTC mesh：摄像头/麦克风真实推流，WebSocket 仅做信令。
 *
 * 每路媒体一条独立 PeerConnection，按方向拆分：
 *   out PC（发布者持有，携带本地轨，主动 offer） / in PC（观看者持有，只 answer）
 * 键为 `${dir}:${userId}:${kind}`（kind = camera | screen）。
 * 远端画面统一存 remoteStreams[`${userId}:${kind}`]，摄像头与屏幕共享互不抢占，
 * 可同时存在（双画面/画中画）。
 */
import { reactive, ref } from 'vue'

const RTC_CONFIG = {
  iceServers: [
    { urls: 'stun:stun.l.google.com:19302' },
    { urls: 'stun:stun1.l.google.com:19302' },
  ],
}

export function useWebRTC(socket, roomId, myId) {
  const localStream = ref(null) // 摄像头（含麦克风）
  const localScreenStream = ref(null) // 屏幕共享回显
  const remoteStreams = reactive({}) // `${userId}:${kind}` -> MediaStream
  const publishing = ref(false) // 摄像头发布中
  const screenSharing = ref(false)
  const micOn = ref(false)
  const cameraOn = ref(false)
  const error = ref('')

  const pcs = new Map() // `${dir}:${userId}:${kind}` -> RTCPeerConnection
  const pendingIce = new Map() // 同上键 -> candidate 队列
  const offered = new Set() // out PC 键，防止重复 offer
  let cameraStream = null
  let screenStream = null
  let lastPeers = [] // 最近一次 roster，发布时用于向所有在线者建连

  function keyOf(dir, userId, kind) {
    return `${dir}:${userId}:${kind || 'camera'}`
  }

  function ensurePc(userId, kind, dir) {
    const key = keyOf(dir, userId, kind)
    if (pcs.has(key)) return pcs.get(key)
    const pc = new RTCPeerConnection(RTC_CONFIG)
    pc.onicecandidate = (event) => {
      if (event.candidate) {
        socket.send('rtc.ice', { to: userId, candidate: event.candidate.toJSON(), kind })
      }
    }
    pc.ontrack = (event) => {
      remoteStreams[`${userId}:${kind}`] = event.streams[0] || new MediaStream([event.track])
    }
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === 'failed') pc.restartIce()
    }
    pcs.set(key, pc)
    return pc
  }

  function dropPc(key) {
    pcs.get(key)?.close()
    pcs.delete(key)
    pendingIce.delete(key)
    offered.delete(key)
  }

  function dropPeerKind(userId, kind) {
    dropPc(keyOf('out', userId, kind))
    dropPc(keyOf('in', userId, kind))
    delete remoteStreams[`${userId}:${kind}`]
  }

  async function flushIce(key) {
    const queue = pendingIce.get(key) || []
    const pc = pcs.get(key)
    if (!pc) return
    for (const candidate of queue) {
      try {
        await pc.addIceCandidate(candidate)
      } catch {
        // 候选过期可忽略
      }
    }
    pendingIce.delete(key)
  }

  function attachLocalTracks(pc, stream) {
    if (!stream) return
    for (const track of stream.getTracks()) {
      const exists = pc.getSenders().some((sender) => sender.track === track)
      if (!exists) pc.addTrack(track, stream)
    }
  }

  /** 发布者向某观看者发起 offer（携带本地轨）。 */
  async function offerTo(userId, kind = 'camera') {
    if (userId === myId) return
    const key = keyOf('out', userId, kind)
    if (offered.has(key) || pcs.has(key)) return
    offered.add(key)
    const pc = ensurePc(userId, kind, 'out')
    attachLocalTracks(pc, kind === 'screen' ? screenStream : cameraStream)
    const offer = await pc.createOffer()
    await pc.setLocalDescription(offer)
    socket.send('rtc.offer', { to: userId, sdp: offer, kind })
  }

  /** 观看者应答发布者的 offer（不含本地轨，纯接收）。 */
  async function handleOffer(from, sdp, kind = 'camera') {
    const key = keyOf('in', from, kind)
    const pc = ensurePc(from, kind, 'in')
    await pc.setRemoteDescription(sdp)
    await flushIce(key)
    const answer = await pc.createAnswer()
    await pc.setLocalDescription(answer)
    socket.send('rtc.answer', { to: from, sdp: answer, kind })
  }

  async function handleAnswer(from, sdp, kind = 'camera') {
    const key = keyOf('out', from, kind)
    const pc = pcs.get(key)
    if (!pc) return
    await pc.setRemoteDescription(sdp)
    await flushIce(key)
  }

  async function handleIce(from, candidate, kind = 'camera') {
    // 对端的 out PC 候选归属我的 in PC；若 in PC 尚未建立（offer 未到）先排队
    let key = keyOf('in', from, kind)
    if (!pcs.has(key) && !pcs.has(keyOf('out', from, kind))) {
      if (!pendingIce.has(key)) pendingIce.set(key, [])
      pendingIce.get(key).push(candidate)
      return
    }
    if (!pcs.has(key)) key = keyOf('out', from, kind)
    const pc = pcs.get(key)
    try {
      await pc.addIceCandidate(candidate)
    } catch {
      // 忽略无效候选
    }
  }

  async function startPublish() {
    if (publishing.value) return true
    try {
      cameraStream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 360 } },
        audio: true,
      })
      localStream.value = cameraStream
      cameraOn.value = true
      micOn.value = true
      publishing.value = true
      socket.send('rtc.publish', { camera: true, mic: true, kind: 'camera' })
      // 服务端随后广播 roster，onRoster 里统一向在线者发起 offer
      return true
    } catch (err) {
      error.value = `无法访问摄像头/麦克风：${err.message || '权限被拒绝'}`
      return false
    }
  }

  /** 摘除我发布的某一路：关掉我持有的 out PC，不影响我作为观看者的 in PC。 */
  function unpublishKind(kind) {
    const mine = kind === 'screen' ? screenStream : cameraStream
    const myTracks = new Set(mine ? mine.getTracks() : [])
    for (const key of [...pcs.keys()]) {
      if (!key.endsWith(`:${kind}`)) continue
      const [, uid] = key.split(':')
      if (offered.has(key) || key.startsWith('out:')) {
        dropPc(key)
      } else {
        // in PC 上若挂过我的轨（双向应答场景），只摘轨保留接收
        const pc = pcs.get(key)
        for (const sender of pc.getSenders()) {
          if (sender.track && myTracks.has(sender.track)) sender.replaceTrack(null)
        }
      }
    }
  }

  function stopPublish() {
    if (cameraStream) cameraStream.getTracks().forEach((track) => track.stop())
    cameraStream = null
    localStream.value = null
    publishing.value = false
    cameraOn.value = false
    micOn.value = false
    socket.send('rtc.unpublish', { kind: 'camera' })
    unpublishKind('camera')
  }

  function toggleMic() {
    if (!cameraStream) return
    const track = cameraStream.getAudioTracks()[0]
    if (!track) return
    track.enabled = !track.enabled
    micOn.value = track.enabled
    socket.send('presence.media', { mic: micOn.value, camera: cameraOn.value })
  }

  function toggleCamera() {
    if (!cameraStream) return
    const track = cameraStream.getVideoTracks()[0]
    if (!track) return
    track.enabled = !track.enabled
    cameraOn.value = track.enabled
    socket.send('presence.media', { mic: micOn.value, camera: cameraOn.value })
  }

  /** 屏幕共享：独立一路发布，与摄像头共存。再次点击停止共享。 */
  async function shareScreen() {
    if (screenSharing.value) {
      stopScreenShare()
      return
    }
    if (!navigator.mediaDevices?.getDisplayMedia) {
      error.value = '当前浏览器不支持屏幕共享'
      return
    }
    try {
      screenStream = await navigator.mediaDevices.getDisplayMedia({ video: true })
      localScreenStream.value = screenStream
      screenSharing.value = true
      socket.send('rtc.publish', { kind: 'screen' })
      const track = screenStream.getVideoTracks()[0]
      track.onended = () => stopScreenShare() // 浏览器“停止共享”按钮
      return true
    } catch (err) {
      error.value = `屏幕共享失败：${err.message || '已取消'}`
      return false
    }
  }

  function stopScreenShare() {
    if (screenStream) screenStream.getTracks().forEach((track) => track.stop())
    screenStream = null
    localScreenStream.value = null
    screenSharing.value = false
    socket.send('rtc.unpublish', { kind: 'screen' })
    unpublishKind('screen')
  }

  function onPeerLeft(payload) {
    // payload: { user_id, kind? } —— kind 缺省表示整条连接退出
    if (!payload) return
    if (payload.kind) {
      dropPeerKind(payload.user_id, payload.kind)
    } else {
      dropPeerKind(payload.user_id, 'camera')
      dropPeerKind(payload.user_id, 'screen')
    }
  }

  /** roster 更新：我是某路的发布者时，向所有其他在线者发起 offer（新加入者由此建连）。 */
  function onRoster(peers) {
    lastPeers = peers || []
    for (const peer of lastPeers) {
      if (peer.user_id === myId) continue
      if (publishing.value) offerTo(peer.user_id, 'camera')
      if (screenSharing.value) offerTo(peer.user_id, 'screen')
    }
  }

  async function handleMessage(msg) {
    switch (msg.type) {
      case 'rtc.offer':
        await handleOffer(msg.from, msg.sdp, msg.kind || 'camera')
        break
      case 'rtc.answer':
        await handleAnswer(msg.from, msg.sdp, msg.kind || 'camera')
        break
      case 'rtc.ice':
        await handleIce(msg.from, msg.candidate, msg.kind || 'camera')
        break
      case 'rtc.peer-left':
        onPeerLeft(msg)
        break
      case 'host.mute-all':
        if (cameraStream) {
          const track = cameraStream.getAudioTracks()[0]
          if (track) {
            track.enabled = false
            micOn.value = false
            socket.send('presence.media', { mic: false, camera: cameraOn.value })
          }
        }
        break
    }
  }

  /** 断线重连后重置全部 PC 状态（保留本地流与发布状态），等 roster 广播后重建连接。 */
  function reset() {
    for (const pc of pcs.values()) pc.close()
    pcs.clear()
    pendingIce.clear()
    offered.clear()
    Object.keys(remoteStreams).forEach((k) => delete remoteStreams[k])
  }

  /** 重连后重新声明发布状态；服务端校验通过即广播 roster，触发各端重新 offer/answer。 */
  function republish() {
    if (publishing.value) {
      socket.send('rtc.publish', { camera: cameraOn.value, mic: micOn.value, kind: 'camera' })
    }
    if (screenSharing.value) {
      socket.send('rtc.publish', { kind: 'screen' })
    }
  }

  function cleanup() {
    if (cameraStream) cameraStream.getTracks().forEach((track) => track.stop())
    if (screenStream) screenStream.getTracks().forEach((track) => track.stop())
    for (const pc of pcs.values()) pc.close()
    pcs.clear()
  }

  return {
    localStream,
    localScreenStream,
    remoteStreams,
    publishing,
    screenSharing,
    micOn,
    cameraOn,
    error,
    handleMessage,
    onRoster,
    startPublish,
    stopPublish,
    reset,
    republish,
    toggleMic,
    toggleCamera,
    shareScreen,
    stopScreenShare,
    cleanup,
  }
}
