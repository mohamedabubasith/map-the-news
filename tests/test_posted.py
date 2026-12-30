import posted


def test_same_subject():
    assert posted.same_subject("Ellora's Kailasa Temple Carved Top-Down", "The Temple Carved From One Rock")
    assert posted.same_subject("Octopus: Three Hearts, Blue Blood", "The Animal With 3 Hearts and Blue Blood")
    assert not posted.same_subject("Why Blue Whales Have Huge Hearts", "Octopus: three hearts and blue blood")
    assert not posted.same_subject("Konark Sun Temple wheels tell time", "Ellora's Kailasa temple carved top-down")


def test_add_skips_logged_video(tmp_path, monkeypatch):
    monkeypatch.setattr(posted, "LOG", tmp_path / "posted.jsonl")
    assert posted.add({"topic": "a b", "youtube": "https://youtube.com/shorts/rkmFyN2Bw70"})
    assert not posted.add({"title": "x", "youtube": "https://www.youtube.com/watch?v=rkmFyN2Bw70"})
    assert posted.repeats("Kailasa temple", titles=["Kailasa Temple Mystery"]) == ["Kailasa Temple Mystery"]


def test_same_event_blocks_follow_ups_not_new_stories():
    from datetime import datetime
    today = datetime.now(posted.IST).strftime("%Y-%m-%d")
    rows = [{"date": today, "topic": "Tesla and SpaceX call off merger talks over valuation",
             "title": "Tesla SpaceX merger called off over valuation; Tesla shares drop 12%"},
            {"date": today, "topic": "Global cyberattacks hit LG battery plants and a Japan IPO",
             "title": "Cyberattacks Hit LG Battery Plants and Delay Japan's Biggest IPO"},
            {"date": "2020-01-01", "topic": "Old story about Brazil floods", "title": "Brazil floods"}]
    assert posted.same_event({"headline": "Tesla shares fall again after SpaceX deal collapse", "keywords": ["tesla"]}, rows)
    assert posted.same_event({"headline": "Musk speaks", "people": [{"name": "Tesla SpaceX"}]}, rows)
    assert not posted.same_event({"headline": "Earthquake hits Japan coast", "keywords": ["japan earthquake"]}, rows)
    assert not posted.same_event({"headline": "Brazil floods return", "keywords": ["brazil floods"]}, rows)  # 2020: too old
    # Run 51713791464: two new stories were skipped over generic words ("blast, least" / "action, trump").
    news = [{"date": today, "topic": "Serbia factory blasts kill at least 11",
             "title": "Serbia Explosion: Prva Iskra Factory Blasts Kill at Least 11"},
            {"date": today, "topic": "Eisenkot meets Trump about Iran",
             "title": "Eisenkot Meets Trump: No Immediate Plan for New Iran Action"}]
    assert not posted.same_event({"headline": "Suicide bomber kills at least 27 at Pakistan funeral",
                                  "keywords": ["pakistan funeral blast"]}, news)
    assert not posted.same_event({"headline": "Talk of US military action against Cuba grows",
                                  "keywords": ["cuba", "trump"]}, news)
    assert posted.same_event({"headline": "Serbia factory blast toll rises", "keywords": ["prva iskra"]}, news)
    # Run 52755431858: "russia, russian" and "ai, model" made new stories look already posted.
    more = [{"date": today, "topic": "Russian drones hit ships in Black Sea",
             "title": "Romania Says Russian Drones Hit Three Ships in Black Sea"},
            {"date": today, "topic": "AI agents hold a virtual wedding",
             "title": "OpenAI Wedding: AI Agents Hold Virtual Wedding, EIM1 Shut Down"}]
    assert not posted.same_event({"headline": "Turkey says Russian S-400 missiles have left the country",
                                  "keywords": ["russia", "turkey s-400"]}, more)
    assert not posted.same_event({"headline": "Google says hacker stole code of new Gemini AI models",
                                  "keywords": ["ai model", "gemini"]}, more)
    assert posted.same_event({"headline": "More Russian drones hit Black Sea ships", "keywords": ["russia"]}, more)
