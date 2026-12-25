"""Unit tests for generated esp_local_ctrl Protobuf modules."""

from sinapse_cli.proto import constants_pb2, esp_local_ctrl_pb2, sec1_pb2, session_pb2


def test_session_data_sec1_roundtrip() -> None:
    """SessionData with Sec1Payload serializes and deserializes cleanly."""
    msg = session_pb2.SessionData()
    msg.sec_ver = session_pb2.SecScheme1
    msg.sec1.msg = sec1_pb2.Session_Command0
    msg.sec1.sc0.client_pubkey = b"\x01" * 32

    raw = msg.SerializeToString()
    parsed = session_pb2.SessionData()
    parsed.ParseFromString(raw)

    assert parsed.sec_ver == session_pb2.SecScheme1
    assert parsed.sec1.msg == sec1_pb2.Session_Command0
    assert parsed.sec1.sc0.client_pubkey == b"\x01" * 32


def test_local_ctrl_message_roundtrip() -> None:
    """LocalCtrlMessage get/set property payloads serialize and deserialize cleanly."""
    req = esp_local_ctrl_pb2.LocalCtrlMessage()
    req.msg = esp_local_ctrl_pb2.TypeCmdGetPropertyValues
    req.cmd_get_prop_vals.indices.extend([0, 1])

    raw = req.SerializeToString()
    parsed = esp_local_ctrl_pb2.LocalCtrlMessage()
    parsed.ParseFromString(raw)

    assert parsed.msg == esp_local_ctrl_pb2.TypeCmdGetPropertyValues
    assert list(parsed.cmd_get_prop_vals.indices) == [0, 1]
    assert constants_pb2.Success == 0
