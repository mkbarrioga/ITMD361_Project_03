(() => {
  "use strict";
  const feed = window.MARC_WRITING;
  const list = document.getElementById("story-list");
  const search = document.getElementById("story-search");
  const reader = document.getElementById("story-reader");
  const title = document.getElementById("story-title");
  const count = document.getElementById("story-count");
  const original = document.getElementById("story-original");
  const content = document.getElementById("story-content");
  const topics = document.getElementById("story-topics");
  const meta = document.getElementById("story-meta");
  const note = document.getElementById("feed-note");
  const stories = Array.isArray(feed?.stories) ? feed.stories : [];
  const format = (date) => new Intl.DateTimeFormat("en-US", {
    year: "numeric", month: "short", day: "numeric", timeZone: "UTC"
  }).format(new Date(date));
  let active = null;
  function choose(story, moveFocus = false) {
    active = story.id;
    title.textContent = story.title;
    meta.textContent = story.author + " · " + format(story.date);
    original.href = story.url;
    topics.replaceChildren(...story.topics.map(topic => {
      const tag = document.createElement("span");
      tag.textContent = topic;
      return tag;
    }));
    // markup is generated from the public feed by the allow-list sanitizer,
    // not parsed from an external page or user input at runtime.
    content.innerHTML = story.html;
    if (!story.hasFeedBody) {
      const msg = document.createElement("p");
      msg.textContent = "Only a feed preview is available. Read the complete story on Medium.";
      content.append(msg);
    }
    list.querySelectorAll("button").forEach(button =>
      button.setAttribute("aria-current", button.dataset.story === active ? "true" : "false"));
    reader.scrollTop = 0;
    if (moveFocus) {
      title.focus({preventScroll: true});
      if (matchMedia("(max-width: 700px)").matches) {
        reader.scrollIntoView({block: "start", behavior: "instant"});
      }
    }
  }
  function renderList() {
    const query = search.value.trim().toLowerCase();
    const filtered = stories.filter(s => [s.title, ...s.topics].join(" ").toLowerCase().includes(query));
    count.textContent = filtered.length + (filtered.length === 1 ? " story" : " stories");
    list.replaceChildren();
    for (const story of filtered) {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "story-choice";
      button.dataset.story = story.id;
      button.setAttribute("aria-current", story.id === active ? "true" : "false");
      button.append(document.createTextNode(story.title));
      const date = document.createElement("time");
      date.dateTime = story.date;
      date.textContent = format(story.date);
      button.append(date);
      button.addEventListener("click", () => choose(story, true));
      item.append(button);
      list.append(item);
    }
    if (!filtered.length) {
      const empty = document.createElement("li");
      empty.textContent = "No matching stories. Change your search or browse the Medium profile.";
      list.append(empty);
    }
  }
  search.addEventListener("input", renderList);
  if (matchMedia("(max-width: 600px)").matches) {
    const nav = document.getElementById("navbar-container");
    nav.scrollLeft = nav.scrollWidth;
  }
  if (stories.length) {
    note.textContent = "Public Medium RSS snapshot · updated " + format(feed.updated) + " (UTC).";
    choose(stories[0]);
    renderList();
  } else {
    count.textContent = "No cached stories available.";
    search.disabled = true;
    note.textContent = "Browse the original Medium profile using the link above.";
  }
})();
