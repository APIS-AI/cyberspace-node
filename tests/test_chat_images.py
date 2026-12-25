import base64
from dataclasses import replace
from io import BytesIO

import pytest
from PIL import Image
from test_sprawl_chat_policy import _world, _login, _chat_bodies
from sprawl_chat_images import encode


def picture(fmt="WEBP", size=(480, 240)):
    out = BytesIO()
    frames = [Image.new("RGB", size, color) for color in ("blue", "red")]
    options = dict(save_all=True, append_images=frames[1:], loop=2, duration=[120, 180])
    frames[0].save(out, fmt, **(options if fmt == "WEBP" else {}))
    return base64.b64encode(out.getvalue()).decode()


@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "WEBP"])
def test_normalize(fmt):
    full, thumb = encode(picture(fmt))
    for data, size in ((full, (480, 240)), (thumb, (240, 120))):
        with Image.open(BytesIO(data)) as im:
            assert im.format == "WEBP" and im.size == size
            if fmt == "WEBP":
                assert im.n_frames == 2 and im.info["loop"] == 2
                for i, duration in enumerate([120, 180]):
                    im.seek(i)
                    im.load()
                    assert im.info["duration"] == duration


def test_chat_images(tmp_path, monkeypatch):
    mod, node, room, people = _world(tmp_path)
    uid, pid, _ = people["owner"]

    def send(data):
        return node.post_room_message(room_id=room, sender_participant_id=pid,
            sender_identity_id=uid, sender_display_name=uid, body="caption",
            chat_mode="whisper", auth_proof=_login(node, uid, pid),
            message_kind="chat_image", image_base64=data)

    def hear(who, **kwargs):
        u, p, _ = people[who]
        return node.page_audible_messages(identity_id=u, participant_id=p,
            auth_proof=_login(node, u, p), **kwargs)["items"]

    with pytest.raises(mod.SprawlNodeError, match="chat_image_invalid"):
        send("bad")
    assert "caption" not in _chat_bodies(node, room)
    mid = send(picture(size=(1440, 720)))
    assert hear("renter")[-1]["has_image"]
    assert "image_base64" not in hear("renter")[-1]
    assert hear("renter")[-1]["image_link"]["payload"]["image_message_id"] == mid

    def toggle(who, enabled):
        user, participant, _ = people[who]
        return node.set_chat_images(identity_id=user, participant_id=participant,
            auth_proof=_login(node, user, participant), enabled=enabled)["node"]

    with pytest.raises(mod.AuthProofError, match="chat_images_forbidden"):
        toggle("renter", False)
    with monkeypatch.context() as patch:
        patch.setattr(node, "_identity_has_node_governing_group_permission",
                      lambda conn, **kw: kw["permission_key"] == "chat.images.manage")
        assert toggle("renter", False)["images_enabled"] is False
    assert not hear("renter", image_message_id=mid)
    assert "image_link" not in hear("renter")[-1]
    assert hear("renter")[-1]["body"] == "caption"
    with pytest.raises(mod.SprawlNodeError, match="chat_images_disabled"):
        send(picture())
    assert toggle("owner", True)["images_enabled"] is True
    assert not hear("far", image_message_id=mid)

    def report(who):
        user, participant, _ = people[who]
        return node.report_chat_image(identity_id=user, participant_id=participant,
            auth_proof=_login(node, user, participant), image_message_id=mid)

    with pytest.raises(mod.SprawlNodeError, match="chat_image_unavailable"):
        report("far")
    assert report("renter") == report("renter") == {"reported": True}
    assert "report_count" not in hear("renter", image_message_id=mid)[0]
    assert hear("owner", image_message_id=mid)[0]["report_count"] == 1
    usage = toggle("owner", True)["image_storage"]
    assert usage["count"] == usage["reported_images"] == 1
    assert 0 < usage["used_bytes"] <= usage["quota_bytes"]
    for size, width in [("thumb", 240), ("medium", 640), ("large", 1280), ("full", 1280)]:
        item = hear("renter", image_message_id=mid, image_size=size)[0]
        with Image.open(BytesIO(base64.b64decode(item["image_base64"]))) as im:
            assert im.size == (width, width // 2)
            assert im.n_frames == 2 and im.info["loop"] == 2
            im.seek(1)
            im.load()
            assert im.info["duration"] == 180
        assert not hear("far", image_message_id=mid, image_size=size)
    monkeypatch.setattr(node, "_identity_has_node_governing_group_permission", lambda *a, **k: True)
    node.delete_room_message(room_id=room, message_id=mid, identity_id=uid,
                             participant_id=pid, auth_proof=_login(node, uid, pid))
    assert not hear("renter", image_message_id=mid)
    with node._connect(node.paths.runtime_db) as conn:
        assert not conn.execute("SELECT * FROM chat_images").fetchall()
    assert not conn.execute("SELECT * FROM chat_image_reports").fetchall()
    mid = send(picture())
    report("renter")
    with node._connect(node.paths.runtime_db) as conn:
        conn.execute("UPDATE chat_images SET expires_at='2000-01-01'")
    assert not hear("renter", image_message_id=mid)
    node._cleanup_public_room_logs()
    assert not conn.execute("SELECT * FROM chat_images").fetchall()
    assert not conn.execute("SELECT * FROM chat_image_reports").fetchall()
    node.config = replace(node.config, chat_image_storage_mib=0)
    with pytest.raises(mod.SprawlNodeError, match="chat_images_disabled"):
        send(picture())
