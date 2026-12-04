from datetime import datetime, timedelta, timezone

from dashboard.stars import FRAME_MINUTES, LOOP_FRAMES, frame_index, make_sky, save_preview_gif, sky_image


def test_sky_is_black_with_white_stars_and_stable_layout():
    img = sky_image(758, 260, 0)
    assert img.size == (758, 260)
    lo, hi = img.getextrema()
    assert lo == 0 and hi == 255
    assert make_sky(253, 87) == make_sky(253, 87)


def test_frames_change_and_loop_seamlessly():
    assert sky_image(300, 120, 1).tobytes() != sky_image(300, 120, 2).tobytes()
    assert sky_image(300, 120, 0).tobytes() == sky_image(300, 120, LOOP_FRAMES).tobytes()


def test_each_kindle_update_moves_one_frame():
    t = datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc)
    later = t + timedelta(minutes=FRAME_MINUTES)
    assert (frame_index(later) - frame_index(t)) % LOOP_FRAMES == 1


def test_preview_gif_has_the_whole_loop(tmp_path):
    from PIL import Image

    path = tmp_path / "sky.gif"
    save_preview_gif(path, 120, 60)
    assert Image.open(path).n_frames == LOOP_FRAMES


def test_bigger_skies_get_proportionally_more_stars_and_tiny_ones_do_not_crash():
    assert len(make_sky(253, 174)) > 1.8 * len(make_sky(253, 87))
    assert sky_image(10, 10, 0).size == (10, 10)
