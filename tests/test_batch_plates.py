from tools import make_batch_plates as batch


def test_wanted_is_the_rack_less_the_test_plate():
    assert batch.wanted(1) == {"3-way": 3, "4-way tee": 17, "5-way": 7, "foot plug": 5}


def test_a_count_can_be_set_per_part():
    assert batch.wanted(1, {"foot plug": 4}) == {"3-way": 3, "4-way tee": 17, "5-way": 7, "foot plug": 4}
    assert "foot plug" not in batch.wanted(1, {"foot plug": 0})


def test_pack_keeps_every_part_on_the_bed_and_apart():
    sizes = [(78.0, 78.0, 80.0)] * 5 + [(78.0, 52.0, 68.0)] * 9
    plates = batch.pack(sizes)
    assert sorted(i for p in plates for i, _, _ in p) == list(range(len(sizes)))
    for placed in plates:
        boxes = [(x - sizes[i][0] / 2, y - sizes[i][1] / 2, x + sizes[i][0] / 2, y + sizes[i][1] / 2) for i, x, y in placed]
        assert all(batch.EDGE - 0.01 <= a and c <= batch.BED - batch.EDGE + 0.01 and batch.EDGE - 0.01 <= b and d <= batch.BED - batch.EDGE + 0.01
                   for a, b, c, d in boxes)
        for n, (a, b, c, d) in enumerate(boxes):
            for e, f, g, h in boxes[n + 1:]:
                assert c + batch.GAP - 0.01 <= e or g + batch.GAP - 0.01 <= a or d + batch.GAP - 0.01 <= f or h + batch.GAP - 0.01 <= b
