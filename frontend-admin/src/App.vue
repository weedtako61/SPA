<template>
  <div v-if="!identity" class="login-shell">
    <form class="login-card" @submit.prevent="signIn">
      <div class="brand-mark">A</div>
      <p class="eyebrow">AQUASPA / CONTROL ROOM</p>
      <h1>Войти в <em>пространство</em></h1>
      <p class="login-copy">Управление каталогом, гостями и атмосферой вашего SPA-комплекса.</p>
      <label class="field">
        <span>Email администратора</span>
        <input v-model.trim="email" type="email" autocomplete="username" placeholder="name@aquaspa.ru" required>
      </label>
      <label class="field">
        <span>Пароль</span>
        <input v-model="password" type="password" autocomplete="current-password" placeholder="Введите пароль" required>
      </label>
      <p v-if="error" class="alert alert-error" role="alert">{{ error }}</p>
      <button class="button button-primary button-wide" type="submit" :disabled="busy">
        {{ busy ? "Проверяем доступ…" : "Войти в кабинет" }}
        <span aria-hidden="true">↗</span>
      </button>
      <p class="login-footnote"><span class="status-dot"></span> Защищённая авторизация · AQUASPA</p>
    </form>
  </div>

  <div v-else class="admin-shell">
    <div v-if="menuOpen" class="mobile-scrim" @click="menuOpen = false"></div>
    <aside class="sidebar" :class="{ 'sidebar-open': menuOpen }">
      <a class="brand" href="/admin/" @click.prevent="select('dashboard')">
        <span class="brand-mark">A</span>
        <span><strong>AQUASPA</strong><small>THERMAL SANCTUARY</small></span>
      </a>

      <div class="sidebar-label">РАБОЧЕЕ ПРОСТРАНСТВО</div>
      <nav class="side-nav" aria-label="Разделы панели">
        <button v-for="item in navMain" :key="item.id" type="button"
          :class="{ active: section === item.id }" @click="select(item.id)">
          <span class="nav-icon">{{ item.icon }}</span><span>{{ item.label }}</span>
          <span v-if="item.id === 'bookings' && dashboard.pending_bookings" class="nav-count">{{ dashboard.pending_bookings }}</span>
        </button>

        <div class="sidebar-label nav-group-label">КОНТЕНТ И КАТАЛОГ</div>
        <button v-for="item in navContent" :key="item.id" type="button"
          :class="{ active: section === item.id }" @click="select(item.id)">
          <span class="nav-icon">{{ item.icon }}</span><span>{{ item.label }}</span>
        </button>

        <div class="sidebar-label nav-group-label">ОПЕРАЦИИ</div>
        <button v-for="item in navOperations" :key="item.id" type="button"
          :class="{ active: section === item.id }" @click="select(item.id)">
          <span class="nav-icon">{{ item.icon }}</span><span>{{ item.label }}</span>
        </button>
      </nav>

      <div class="sidebar-bottom">
        <div class="sidebar-status"><span class="status-dot"></span> Система активна</div>
        <div class="account-card">
          <div class="avatar">{{ initials(identity.email) }}</div>
          <div class="account-copy"><strong>{{ identity.email }}</strong><small>{{ identity.role === "owner" ? "Владелец проекта" : "Менеджер" }}</small></div>
          <button class="icon-button" type="button" aria-label="Выйти" title="Выйти" @click="signOut">↗</button>
        </div>
      </div>
    </aside>

    <main class="admin-main">
      <header class="topbar">
        <button class="mobile-menu" type="button" aria-label="Открыть меню" @click="menuOpen = !menuOpen">☰</button>
        <div class="breadcrumbs"><span>AQUASPA</span><b>/</b><strong>{{ title }}</strong></div>
        <div class="topbar-right">
          <span class="secure-label"><span class="status-dot"></span> Защищённая сессия</span>
          <button class="icon-button refresh-button" type="button" title="Обновить данные" aria-label="Обновить данные" @click="load">↻</button>
        </div>
      </header>

      <section class="page-content">
        <div class="page-heading">
          <div>
            <p class="eyebrow">{{ sectionEyebrow }}</p>
            <h1>{{ title }}</h1>
            <p class="page-description">{{ description }}</p>
          </div>
          <div class="heading-actions">
            <button v-if="section === 'services' || section === 'categories'" class="button button-primary" type="button" @click="openCreate">
              <span>＋</span> {{ section === "services" ? "Новая услуга" : "Новый раздел" }}
            </button>
            <label v-else-if="section === 'media'" class="button button-primary upload-trigger">
              ＋ Загрузить медиа
              <input type="file" accept="image/jpeg,image/png,image/webp,video/mp4,video/webm" multiple @change="uploadLibraryFiles($event)">
            </label>
            <button v-else-if="config" class="button button-primary" type="button" @click="openCreate">＋ Добавить</button>
          </div>
        </div>

        <p v-if="error" class="alert alert-error" role="alert">{{ error }}</p>
        <p v-if="notice" class="alert alert-success" role="status">{{ notice }}</p>

        <div v-if="loading" class="loading-panel"><span class="spinner"></span> Загружаем данные AQUASPA…</div>

        <template v-else>
          <!-- DASHBOARD -->
          <section v-if="section === 'dashboard'" class="dashboard-view">
            <div class="welcome-panel">
              <div><p class="eyebrow">ПАНЕЛЬ ВЛАДЕЛЬЦА / {{ todayLabel }}</p><h2>Добро пожаловать в <em>AQUASPA</em></h2><p>Операционная картина вашего пространства — в одном месте.</p></div>
              <div class="welcome-orbit"><span>A</span><i></i><b></b></div>
            </div>
            <div class="metric-grid">
              <article class="metric-card"><span class="metric-icon">◷</span><small>ЗАПИСИ СЕГОДНЯ</small><strong>{{ dashboard.today_bookings ?? 0 }}</strong><span class="metric-hint">По часовому поясу {{ dashboard.salon_timezone || "салона" }}</span></article>
              <article class="metric-card"><span class="metric-icon">◎</span><small>ОЖИДАЮТ ПОДТВЕРЖДЕНИЯ</small><strong>{{ dashboard.pending_bookings ?? 0 }}</strong><span class="metric-hint">Заявки со статусом «Ожидает»</span></article>
              <article class="metric-card"><span class="metric-icon">✧</span><small>АКТИВНЫЕ УСЛУГИ</small><strong>{{ dashboard.active_services ?? 0 }}</strong><span class="metric-hint">{{ dashboard.active_categories ?? 0 }} разделов каталога</span></article>
              <article class="metric-card"><span class="metric-icon">⇢</span><small>ЛИСТ ОЖИДАНИЯ</small><strong>{{ dashboard.waiting_guests ?? 0 }}</strong><span class="metric-hint">Гости ожидают свободный слот</span></article>
            </div>
            <div class="dashboard-grid">
              <article class="surface recent-panel">
                <div class="surface-heading"><div><p class="eyebrow">ПОСЛЕДНИЕ СОБЫТИЯ</p><h2>Новые бронирования</h2></div><button class="text-button" type="button" @click="select('bookings')">Все записи ↗</button></div>
                <div v-if="!dashboard.recent_bookings?.length" class="empty-state"><span>✧</span><strong>Пока нет бронирований</strong><small>Новые записи появятся здесь после заявки гостя.</small></div>
                <div v-else class="recent-list">
                  <div v-for="booking in dashboard.recent_bookings" :key="booking.id" class="recent-row">
                    <div class="recent-code"><strong>{{ booking.code }}</strong><small>{{ dateTime(booking.start_at) }}</small></div>
                    <div class="recent-guest"><strong>{{ booking.guest_name }}</strong><small>{{ booking.service_title }}</small></div>
                    <span class="status-pill" :class="'status-' + booking.status">{{ statusName(booking.status) }}</span>
                  </div>
                </div>
              </article>
              <article class="surface quick-panel">
                <p class="eyebrow">БЫСТРЫЕ ДЕЙСТВИЯ</p><h2>Управляйте впечатлением</h2>
                <button type="button" class="quick-action" @click="select('services')"><span>✧</span><div><strong>Добавить услугу</strong><small>Новый ритуал в каталоге</small></div><b>↗</b></button>
                <button type="button" class="quick-action" @click="select('categories')"><span>▤</span><div><strong>Создать раздел</strong><small>Новая категория услуг</small></div><b>↗</b></button>
                <button type="button" class="quick-action" @click="select('media')"><span>▧</span><div><strong>Загрузить фото или видео</strong><small>Файлы сохраняются в проект</small></div><b>↗</b></button>
              </article>
            </div>
          </section>

          <!-- CATEGORIES -->
          <section v-else-if="section === 'categories'" class="surface catalog-panel">
            <div class="surface-heading"><div><p class="eyebrow">СТРУКТУРА КАТАЛОГА</p><h2>{{ filteredCategories.length }} разделов в списке</h2></div><div class="toolbar-filters"><select v-model="categoryStatusFilter" aria-label="Статус разделов"><option value="active">Опубликованные</option><option value="hidden">Скрытые</option><option value="all">Все разделы</option></select><span class="muted-note">Скрытые разделы можно вернуть</span></div></div>
            <div v-if="!filteredCategories.length" class="empty-state"><span>✧</span><strong>Разделов пока нет</strong><small>Создайте первый раздел каталога.</small></div>
            <div v-else class="category-list">
              <article v-for="category in filteredCategories" :key="category.id" class="category-row"  :class="{ 'category-hidden': !category.is_active }">
                <div class="category-mark">0{{ category.sort_order || category.id }}</div>
                <div class="category-info"><strong>{{ category.title }}</strong><small>/{{ category.slug }} · {{ category.description || "Описание не задано" }}</small></div>
                <div class="category-meta"><strong>{{ category.services_count || 0 }}</strong><small>услуг</small></div>
                <span class="status-pill" :class="category.is_active ? 'status-confirmed' : 'status-cancelled'">{{ category.is_active ? "Опубликован" : "Скрыт" }}</span>
                <div class="row-actions"><button class="text-button" type="button" @click="editCategory(category)">Изменить</button><button class="text-button" :class="{ 'danger-text': category.is_active }" type="button" @click="setCategoryActive(category, !category.is_active)">{{ category.is_active ? "Скрыть" : "Опубликовать" }}</button></div>
              </article>
            </div>
          </section>

          <!-- SERVICES -->
          <section v-else-if="section === 'services'" class="surface">
            <div class="surface-heading"><div><p class="eyebrow">ПУБЛИЧНЫЙ КАТАЛОГ</p><h2>{{ filteredServices.length }} показано · {{ total }} в базе</h2></div><div class="toolbar-filters"><input v-model="search" class="search-input" placeholder="Поиск услуги…" aria-label="Поиск услуги"><select v-model="categoryFilter" aria-label="Фильтр по разделу"><option value="">Все разделы</option><option v-for="category in categories" :key="category.id" :value="category.id">{{ category.title }}</option></select><select v-model="serviceStatusFilter" aria-label="Статус услуг" @change="page=1;load()"><option value="active">Опубликованные</option><option value="hidden">Скрытые</option><option value="all">Все услуги</option></select></div></div>
            <div class="service-admin-grid">
              <article v-for="service in filteredServices" :key="service.id" class="service-admin-card"  :class="{ 'is-hidden': !service.is_active }">
                <div class="service-admin-media">
                  <template v-if="service.media?.length">
                    <img v-if="service.media[0].media_type === 'image'" :src="service.media[0].url" :alt="service.media[0].alt_text || service.title">
                    <video v-else :src="service.media[0].url" controls playsinline preload="metadata"></video>
                    <span class="media-counter">{{ service.media.length }} медиа</span>
                  </template>
                  <div v-else class="media-empty"><span>✧</span><small>НЕТ ОБЛОЖКИ</small></div>
                  <span class="status-pill" :class="service.is_active ? 'status-confirmed' : 'status-cancelled'">{{ service.is_active ? "Активна" : "Скрыта" }}</span>
                </div>
                <div class="service-admin-body">
                  <div class="eyebrow">ID {{ service.id }} · {{ categoryTitle(service.category_id) }} · {{ service.slug || "адрес не задан" }}</div>
                  <h3>{{ service.title || ("Услуга без названия · #" + service.id) }}</h3>
                  <p>{{ service.short_desc || "Краткое описание не задано." }}</p>
                  <div class="service-admin-resources"><small>Помещения: {{ roomNames(service.room_ids || []) }}</small><small v-if="service.requires_master">Мастера: {{ masterNames(service.master_ids || []) }}</small></div>
                  <div class="service-admin-meta"><span>◷ {{ service.duration_min }} мин</span><strong>{{ money(service.price_minor) }}</strong></div>
                  <div class="row-actions"><button class="button button-secondary button-small" type="button" @click="editService(service)">Редактировать «{{ service.title || ("#" + service.id) }}»</button><button class="text-button" :class="{ 'danger-text': service.is_active }" type="button" @click="setServiceActive(service, !service.is_active)">{{ service.is_active ? "Скрыть" : "Опубликовать" }}</button></div>
                </div>
              </article>
            </div>
            <div v-if="!filteredServices.length" class="empty-state"><span>✧</span><strong>Услуги не найдены</strong><small>Измените фильтр или создайте новую услугу.</small></div>
            <div v-if="total > pageSize" class="pagination"><span>Страница {{ page }} · Всего {{ total }}</span><div><button class="button button-secondary button-small" type="button" :disabled="page <= 1" @click="page--;load()">Назад</button><button class="button button-secondary button-small" type="button" :disabled="page * pageSize >= total" @click="page++;load()">Далее</button></div></div>
          </section>

          <!-- MEDIA LIBRARY -->
          <section v-else-if="section === 'media'" class="media-view">
            <div class="media-toolbar"><div><p class="eyebrow">ФАЙЛОВОЕ ХРАНИЛИЩЕ</p><h2>{{ total }} файлов в библиотеке</h2><small>Загруженные материалы хранятся локально в backend/media и раздаются через /media/.</small></div>
              <div class="toolbar-filters"><select v-model="mediaFilter" @change="load"><option value="">Все типы</option><option value="image">Изображения</option><option value="video">Видео</option></select></div>
            </div>
            <div v-if="media.length" class="media-grid">
              <article v-for="asset in media" :key="asset.id" class="media-card">
                <div class="media-preview">
                  <img v-if="asset.media_type === 'image'" :src="asset.url" :alt="asset.alt_text || asset.original_name" loading="lazy">
                  <video v-else :src="asset.url" controls playsinline preload="metadata"></video>
                  <span class="media-type">{{ asset.media_type === "image" ? "ФОТО" : "ВИДЕО" }}</span>
                </div>
                <div class="media-card-body">
                  <strong :title="asset.original_name">{{ asset.original_name }}</strong>
                  <small>{{ bytes(asset.size_bytes) }} · {{ asset.usage_count }} {{ plural(asset.usage_count, ["карточка", "карточки", "карточек"]) }}</small>
                  <label class="field compact-field"><span>Alt-текст / описание</span><input v-model="asset.alt_text" maxlength="255" placeholder="Описание медиа"></label>
                  <div class="row-actions"><button class="text-button" type="button" @click="saveMediaAlt(asset)">Сохранить</button><button class="text-button danger-text" type="button" :disabled="asset.usage_count > 0" :title="asset.usage_count ? 'Сначала удалите файл из карточек услуг' : 'Удалить файл'" @click="deleteMedia(asset)">Удалить</button></div>
                </div>
              </article>
            </div>
            <div v-if="total > pageSize" class="pagination"><span>Страница {{ page }} · Всего {{ total }}</span><div><button class="button button-secondary button-small" type="button" :disabled="page <= 1" @click="page--;load()">Назад</button><button class="button button-secondary button-small" type="button" :disabled="page * pageSize >= total" @click="page++;load()">Далее</button></div></div>
            <div v-else-if="!media.length" class="empty-state media-empty-state"><span>▧</span><strong>Медиатека пока пуста</strong><small>Добавьте фотографии интерьера, обложки услуг или короткие видео.</small><label class="button button-secondary upload-trigger">Выбрать файлы<input type="file" multiple accept="image/jpeg,image/png,image/webp,video/mp4,video/webm" @change="uploadLibraryFiles($event)"></label></div>
          </section>

          <!-- BOOKINGS / WAITLIST / GENERIC -->
          <section v-else-if="section === 'bookings' || section === 'waitlist' || section === 'audit-log' || config" class="surface table-surface">
            <div class="surface-heading"><div><p class="eyebrow">{{ sectionEyebrow }}</p><h2>{{ total }} {{ section === "bookings" ? "записей" : section === "waitlist" ? "заявок" : "элементов" }}</h2></div>
              <div class="toolbar-filters">
                <template v-if="section === 'bookings'"><input v-model="dateFrom" type="date" aria-label="Дата с" @change="load"><input v-model="dateTo" type="date" aria-label="Дата по" @change="load"></template>
                <select v-if="section === 'bookings' || section === 'waitlist'" v-model="statusFilter" aria-label="Фильтр статуса" @change="load"><option value="">Все статусы</option><option v-for="value in (section === 'bookings' ? statuses : waitStatuses)" :key="value" :value="value">{{ statusName(value) }}</option></select>
                <button class="button button-secondary button-small" type="button" @click="load">↻ Обновить</button>
              </div>
            </div>
            <div class="table-scroll">
              <table>
                <thead><tr><th v-for="column in columns" :key="column">{{ label(column) }}</th><th>ДЕЙСТВИЯ</th></tr></thead>
                <tbody>
                  <tr v-for="row in rows" :key="row.id ?? row.code">
                    <td v-for="column in columns" :key="column">
                      <span v-if="column === 'status'" class="status-pill" :class="'status-' + row[column]">{{ statusName(row[column]) }}</span>
                      <span v-else-if="column === 'price_minor'">{{ money(row[column]) }}</span>
                      <span v-else>{{ formatValue(row[column]) }}</span>
                    </td>
                    <td class="table-actions">
                      <template v-if="section === 'bookings'"><button class="text-button" type="button" @click="bookingDetail(row)">Карточка</button><select :value="row.status" aria-label="Изменить статус" @change="changeStatus(row,$event)"><option v-for="value in statuses" :key="value" :value="value">{{ statusName(value) }}</option></select></template>
                      <template v-else-if="section === 'waitlist'"><select :value="row.status" aria-label="Изменить статус" @change="changeStatus(row,$event)"><option v-for="value in waitStatuses" :key="value" :value="value">{{ statusName(value) }}</option></select></template>
                      <template v-else-if="config"><button class="text-button" type="button" @click="openEdit(row)">Изменить</button><button class="text-button danger-text" type="button" @click="deactivateRow(row)">Отключить</button></template>
                    </td>
                  </tr>
                </tbody>
              </table>
              <div v-if="!rows.length" class="empty-state"><span>✧</span><strong>Здесь пока пусто</strong><small>Когда появятся данные, они будут отображаться в этой таблице.</small></div>
            </div>
            <div class="pagination"><span>Страница {{ page }} · Всего {{ total }}</span><div><button class="button button-secondary button-small" type="button" :disabled="page <= 1" @click="page--;load()">Назад</button><button class="button button-secondary button-small" type="button" :disabled="page * pageSize >= total" @click="page++;load()">Далее</button></div></div>
          </section>

          <!-- PROMO VIDEO SLOTS -->
          <section v-else-if="section === 'promo-videos'" class="promo-grid">
            <article v-for="video in videos" :key="video.slot_key" class="surface promo-card">
              <div class="promo-preview">
                <video v-if="video.video_url || video.webm_url" :poster="video.poster_url || undefined" controls playsinline preload="metadata">
                  <source v-if="video.webm_url" :src="video.webm_url" type="video/webm"><source v-if="video.video_url" :src="video.video_url" type="video/mp4">
                </video>
                <img v-else-if="video.poster_url" :src="video.poster_url" :alt="video.title">
                <div v-else class="media-empty"><span>✧</span><small>ПРОМО-СЛОТ</small></div>
              </div>
              <div class="promo-fields"><p class="eyebrow">{{ video.slot_key }}</p><label class="field"><span>Заголовок</span><input v-model="video.title"></label><label class="field"><span>Подзаголовок</span><input v-model="video.subtitle"></label><label class="switch-field"><input v-model="video.is_active" type="checkbox"><span>Показывать на сайте</span></label>
                <div class="two-columns"><label class="field"><span>Видео MP4 / WebM</span><input type="file" accept="video/mp4,video/webm" @change="uploadPromo($event,video.slot_key,'video')"></label><label class="field"><span>Постер</span><input type="file" accept="image/jpeg,image/png,image/webp" @change="uploadPromo($event,video.slot_key,'poster')"></label></div>
                <button class="button button-primary button-small" type="button" @click="saveVideo(video)">Сохранить блок</button>
              </div>
            </article>
          </section>

          <!-- SETTINGS -->
          <section v-else-if="section === 'settings'" class="surface settings-panel">
            <div class="surface-heading"><div><p class="eyebrow">КОНФИГУРАЦИЯ ПРОЕКТА</p><h2>Параметры салона</h2></div><span class="muted-note">Только владелец может изменять настройки</span></div>
            <div class="form-grid">
              <label class="field"><span>Валюта (ISO)</span><input v-model="settings.currency" maxlength="3" :disabled="identity.role !== 'owner'"></label>
              <label class="field"><span>Часовой пояс IANA</span><input v-model="settings.salon_timezone" placeholder="Europe/Moscow" :disabled="identity.role !== 'owner'"></label>
              <label class="field"><span>Шаг слотов, минут</span><input v-model.number="settings.slot_step_min" type="number" min="5" max="120" :disabled="identity.role !== 'owner'"></label>
              <label class="field"><span>Горизонт записи, дней</span><input v-model.number="settings.booking_horizon_days" type="number" min="1" max="365" :disabled="identity.role !== 'owner'"></label>
              <label class="field"><span>Удержание слота, минут</span><input v-model.number="settings.pending_ttl_minutes" type="number" min="1" max="120" :disabled="identity.role !== 'owner'"></label>
              <label class="field"><span>Отмена до визита, часов</span><input v-model.number="settings.cancel_before_hours" type="number" min="0" max="720" :disabled="identity.role !== 'owner'"></label>
              <label class="switch-field"><input v-model="settings.auto_confirm" type="checkbox" :disabled="identity.role !== 'owner'"><span>Автоматически подтверждать новые бронирования</span></label>
            </div>
            <div class="working-hours"><p class="eyebrow">РАСПИСАНИЕ РАБОТЫ</p><h3>Часы работы по дням</h3>
              <div v-for="day in weekDays" :key="day.id" class="hours-row"><strong>{{ day.label }}</strong><label class="switch-field"><input v-model="workingHours[day.id].closed" type="checkbox" :disabled="identity.role !== 'owner'"><span>Выходной</span></label><input v-model="workingHours[day.id].start" type="time" :disabled="identity.role !== 'owner' || workingHours[day.id].closed"><span class="hours-separator">—</span><input v-model="workingHours[day.id].end" type="time" :disabled="identity.role !== 'owner' || workingHours[day.id].closed"></div>
            </div>
            <button v-if="identity.role === 'owner'" class="button button-primary" type="button" @click="saveSettings">Сохранить настройки</button>
          </section>
        </template>
      </section>
    </main>

    <!-- EDITOR MODAL -->
    <div v-if="editorOpen" class="modal-backdrop" @click.self="editorOpen = false">
      <section class="editor-modal" role="dialog" aria-modal="true" :aria-labelledby="'editor-heading'">
        <div class="modal-heading"><div><p class="eyebrow">{{ editingId ? "РЕДАКТИРОВАНИЕ" : "НОВАЯ ЗАПИСЬ" }}</p><h2 id="editor-heading">{{ editorTitle }}</h2><p v-if="section === 'services' && editingId" class="editor-context">ID {{ editingId }} · {{ categoryTitle(form.category_id) }} · {{ form.slug || "без адреса" }}</p></div><button class="icon-button" type="button" aria-label="Закрыть" @click="editorOpen = false">×</button></div>
        <form @submit.prevent="saveEditor">
          <div v-if="section === 'services'" class="service-editor">
            <div class="form-grid">
              <label class="field"><span>Раздел каталога *</span><select v-model.number="form.category_id" required><option :value="0" disabled>Выберите раздел</option><option v-for="category in categories.filter(c => c.is_active)" :key="category.id" :value="category.id">{{ category.title }}</option></select></label>
              <label class="field"><span>Адрес услуги (slug) *</span><input v-model.trim="form.slug" pattern="[a-z0-9-]+" maxlength="100" required placeholder="russkaya-banya"></label>
              <label class="field field-span"><span>Название *</span><input v-model.trim="form.title" maxlength="160" required placeholder="Русская баня с парением"></label>
              <label class="field field-span"><span>Краткое описание</span><input v-model.trim="form.short_desc" maxlength="300" placeholder="Главная идея ритуала в одном предложении"></label>
              <label class="field field-span"><span>Полное описание</span><textarea v-model="form.description" rows="4" maxlength="10000" placeholder="Расскажите о ритуале, ощущениях и особенностях…"></textarea></label>
              <label class="field"><span>Длительность, минут *</span><input v-model.number="form.duration_min" type="number" min="1" max="600" required></label>
              <label class="field"><span>Технический интервал, минут</span><input v-model.number="form.buffer_min" type="number" min="0" max="180"></label>
              <label class="field"><span>Цена, {{ settings.currency || "RUB" }}</span><input v-model.number="form.price_amount" type="number" min="0" :step="priceInputStep"></label>
              <label class="field"><span>Минимальное время до записи, минут</span><input v-model.number="form.min_lead_minutes" type="number" min="0" max="43200"></label>
              <label class="field"><span>Помещения *</span><select v-model="form.room_ids" multiple size="4" :required="form.is_active"><option v-for="room in options.rooms.filter(r => r.is_active)" :key="room.id" :value="room.id">{{ room.name }}</option></select><small>Обязательно для публикации: без активного помещения система не сможет построить календарь свободных слотов.</small></label>
              <label v-if="form.requires_master" class="field"><span>Мастера *</span><select v-model="form.master_ids" multiple size="4" :required="form.is_active"><option v-for="master in options.masters.filter(m => m.is_active)" :key="master.id" :value="master.id">{{ master.full_name }} — {{ master.specialty }}</option></select><small>Назначьте хотя бы одного активного мастера и проверьте его смены в разделе «Графики мастеров».</small></label>
              <label class="field"><span>Дополнения</span><select v-model="form.addon_ids" multiple size="4"><option v-for="addon in options.addons" :key="addon.id" :value="addon.id">{{ addon.title }}</option></select><small>Дополнительные опции в процессе записи</small></label>
            </div>
            <div class="switch-row"><label class="switch-field"><input v-model="form.requires_master" type="checkbox"><span>Нужен мастер</span></label><label class="switch-field"><input v-model="form.is_featured" type="checkbox"><span>Рекомендуемая услуга</span></label><label class="switch-field"><input v-model="form.is_active" type="checkbox"><span>Опубликована</span></label></div>
            <div class="media-picker">
              <div class="surface-heading"><div><p class="eyebrow">КОНТЕНТ КАРТОЧКИ</p><h3>Фото и видео услуги</h3></div><label class="button button-secondary button-small upload-trigger">＋ Загрузить файлы<input type="file" multiple accept="image/jpeg,image/png,image/webp,video/mp4,video/webm" @change="uploadForService($event)"></label></div>
              <p class="helper-copy">Выберите материалы из медиатеки. Файлы сохраняются на сервере проекта и доступны публичному каталогу.</p>
              <div v-if="options.media.length" class="picker-grid">
                <label v-for="asset in options.media" :key="asset.id" class="picker-item" :class="{ selected: form.media_ids.includes(asset.id) }">
                  <input v-model="form.media_ids" type="checkbox" :value="asset.id">
                  <img v-if="asset.media_type === 'image'" :src="asset.url" :alt="asset.alt_text || asset.original_name">
                  <video v-else :src="asset.url" muted playsinline preload="metadata"></video>
                  <span>{{ asset.media_type === "image" ? "ФОТО" : "ВИДЕО" }} · {{ asset.original_name }}</span>
                </label>
              </div>
              <div v-else class="picker-empty">Медиатека пуста — загрузите первое фото или видео.</div>
            </div>
          </div>

          <div v-else-if="section === 'categories'" class="form-grid">
            <label class="field"><span>Название раздела *</span><input v-model.trim="form.title" maxlength="120" required placeholder="Бани и парение"></label>
            <label class="field"><span>Slug *</span><input v-model.trim="form.slug" pattern="[a-z0-9-]+" maxlength="80" required placeholder="banya"></label>
            <label class="field field-span"><span>Описание</span><textarea v-model="form.description" rows="3" maxlength="2000"></textarea></label>
            <label class="field"><span>Порядок отображения</span><input v-model.number="form.sort_order" type="number" min="0"></label>
            <label class="switch-field"><input v-model="form.is_active" type="checkbox"><span>Показывать на сайте</span></label>
          </div>

          <div v-else class="form-grid">
            <template v-for="field in config?.fields || []" :key="field.key">
              <label v-if="field.type !== 'checkbox'" class="field" :class="{ 'field-span': field.wide }">
                <span>{{ field.label }}{{ field.required ? " *" : "" }}</span>
                <textarea v-if="field.type === 'textarea'" v-model="form[field.key]" :rows="field.rows || 4" :maxlength="field.maxlength" :required="field.required" :placeholder="field.placeholder"></textarea>
                <select v-else-if="field.type === 'select' || field.type === 'multiselect'" v-model="form[field.key]" :multiple="field.type === 'multiselect'" :size="field.type === 'multiselect' ? 4 : undefined" :required="field.required">
                  <option v-if="field.type === 'select' && field.optional" :value="null">Не назначено</option>
                  <option v-for="option in fieldOptions(field)" :key="String(option.value)" :value="option.value">{{ option.label }}</option>
                </select>
                <input v-else v-model="form[field.key]" :type="field.type === 'money' || field.type === 'number' ? 'number' : field.type === 'datetime' ? 'datetime-local' : field.type" :min="field.min" :max="field.max" :step="field.step ?? (field.type === 'money' ? priceInputStep : undefined)" :maxlength="field.maxlength" :required="field.required" :placeholder="field.placeholder">
                <small v-if="field.help">{{ field.help }}</small>
              </label>
              <label v-else class="switch-field"><input v-model="form[field.key]" type="checkbox"><span>{{ field.label }}</span></label>
            </template>
          </div>
          <p v-if="editorError" class="alert alert-error" role="alert">{{ editorError }}</p>
          <div class="modal-actions"><button class="button button-quiet" type="button" @click="editorOpen = false">Отмена</button><button class="button button-primary" type="submit" :disabled="saving">{{ saving ? "Сохраняем…" : "Сохранить изменения" }}</button></div>
        </form>
      </section>
    </div>

    <!-- BOOKING DETAILS -->
    <div v-if="detail" class="modal-backdrop" @click.self="detail = null">
      <section class="editor-modal detail-modal" role="dialog" aria-modal="true">
        <div class="modal-heading"><div><p class="eyebrow">КАРТОЧКА ГОСТЯ</p><h2>Бронирование {{ detail.code }}</h2></div><button class="icon-button" type="button" aria-label="Закрыть" @click="detail = null">×</button></div>
        <div class="detail-grid"><template v-for="(value,key) in detail" :key="key"><span>{{ label(String(key)) }}</span><strong>{{ formatValue(value) }}</strong></template></div>
        <p class="helper-copy">Доступ к контактам и чувствительным заметкам предоставляется только авторизованным сотрудникам. Не экспортируйте эти данные в публичные отчёты.</p>
        <div class="modal-actions"><button class="button button-primary" type="button" @click="detail = null">Закрыть</button></div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

type Row = Record<string, any>;
type Identity = { id: number; email: string; role: "owner" | "manager" };
type Field = {
  key: string; label: string; type: string; required?: boolean; optional?: boolean;
  wide?: boolean; rows?: number; maxlength?: number; placeholder?: string;
  min?: number; max?: number; step?: number; help?: string; source?: string;
  options?: { value: string | number | null; label: string }[];
};
type Config = { path: string; label: string; columns: string[]; template: Row; fields: Field[] };
type Media = { id: number; url: string; media_type: "image" | "video"; mime_type: string; size_bytes: number; alt_text: string; sort_order: number; original_name: string; usage_count: number };
const BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";
let csrf = "";
const identity = ref<Identity | null>(null);
const email = ref("");
const password = ref("");
const busy = ref(false);
const saving = ref(false);
const loading = ref(false);
const error = ref("");
const notice = ref("");
const section = ref("dashboard");
const menuOpen = ref(false);
const rows = ref<Row[]>([]);
const total = ref(0);
const page = ref(1);
const pageSize = 50;
const search = ref("");
const categoryFilter = ref("");
const serviceStatusFilter = ref("active");
const categoryStatusFilter = ref("active");
const mediaFilter = ref("");
const categories = ref<Row[]>([]);
const media = ref<Media[]>([]);
const options = ref<{ rooms: Row[]; addons: Row[]; masters: Row[]; services: Row[]; media: Media[] }>({
  rooms: [], addons: [], masters: [], services: [], media: []
});
const dashboard = ref<Row>({});
const videos = ref<Row[]>([]);
const settings = ref<Row>({});
const currencyDigits = computed(() => {
  try {
    return new Intl.NumberFormat("en", {
      style: "currency",
      currency: settings.value.currency || "RUB"
    }).resolvedOptions().maximumFractionDigits;
  } catch {
    return 2;
  }
});
const priceInputStep = computed(() => 1 / (10 ** (currencyDigits.value ?? 2)));
const currencyScale = computed(() => 10 ** (currencyDigits.value ?? 2));
const workingHours = ref<Record<string, { closed: boolean; start: string; end: string }>>({});
const editorOpen = ref(false);
const editorError = ref("");
const editingId = ref<number | null>(null);
const form = ref<Row>({});
const detail = ref<Row | null>(null);
const dateFrom = ref("");
const dateTo = ref("");
const statusFilter = ref("");

const navMain = [
  { id: "dashboard", label: "Обзор", icon: "⌂" },
  { id: "bookings", label: "Бронирования", icon: "◷" },
  { id: "waitlist", label: "Лист ожидания", icon: "↗" }
];
const navContent = [
  { id: "categories", label: "Разделы каталога", icon: "▤" },
  { id: "services", label: "Услуги", icon: "✧" },
  { id: "media", label: "Медиатека", icon: "▧" },
  { id: "promo-videos", label: "Промо-зоны", icon: "▷" }
];
const navOperations = [
  { id: "masters", label: "Мастера", icon: "♙" },
  { id: "rooms", label: "Помещения", icon: "▦" },
  { id: "addons", label: "Дополнения", icon: "＋" },
  { id: "schedules", label: "Графики мастеров", icon: "▥" },
  { id: "time-blocks", label: "Блокировки", icon: "⊘" },
  { id: "settings", label: "Настройки", icon: "⚙" },
  { id: "audit-log", label: "Журнал действий", icon: "≡" }
];
const statuses = ["pending", "confirmed", "completed", "cancelled", "no_show", "expired"];
const waitStatuses = ["waiting", "notified", "booked", "expired"];
const weekDays = [
  { id: "0", label: "Понедельник" }, { id: "1", label: "Вторник" },
  { id: "2", label: "Среда" }, { id: "3", label: "Четверг" },
  { id: "4", label: "Пятница" }, { id: "5", label: "Суббота" },
  { id: "6", label: "Воскресенье" }
];

const configs: Record<string, Config> = {
  masters: {
    path: "/admin/masters", label: "Мастера",
    columns: ["full_name", "specialty", "experience_years", "is_active"],
    template: { full_name: "", specialty: "", experience_years: 0, bio: "", avatar_url: null, is_active: true, service_ids: [] },
    fields: [
      { key: "full_name", label: "Имя и фамилия", type: "text", required: true },
      { key: "specialty", label: "Специализация", type: "text" },
      { key: "experience_years", label: "Опыт, лет", type: "number", min: 0, max: 80 },
      { key: "avatar_url", label: "URL аватара (опционально)", type: "text" },
      { key: "bio", label: "Биография", type: "textarea", wide: true, maxlength: 5000 },
      { key: "service_ids", label: "Услуги мастера", type: "multiselect", source: "services", help: "Выберите услуги, которые мастер выполняет." },
      { key: "is_active", label: "Активен", type: "checkbox" }
    ]
  },
  rooms: {
    path: "/admin/rooms", label: "Помещения",
    columns: ["name", "zone_type", "temp_c", "humidity_pct", "capacity", "is_active"],
    template: { name: "", zone_type: "spa_room", temp_c: null, humidity_pct: null, capacity: 2, is_active: true },
    fields: [
      { key: "name", label: "Название помещения", type: "text", required: true },
      { key: "zone_type", label: "Тип зоны", type: "select", required: true, options: [{value:"banya",label:"Русская баня"},{value:"hammam",label:"Хаммам"},{value:"sauna",label:"Сауна"},{value:"spa_room",label:"SPA-зона"}] },
      { key: "temp_c", label: "Температура, °C", type: "number", min: 0, max: 120 },
      { key: "humidity_pct", label: "Влажность, %", type: "number", min: 0, max: 100 },
      { key: "capacity", label: "Вместимость", type: "number", min: 1, max: 50, required: true },
      { key: "is_active", label: "Активно", type: "checkbox" }
    ]
  },
  addons: {
    path: "/admin/addons", label: "Дополнения",
    columns: ["title", "price_minor", "extra_duration_min", "is_active"],
    template: { title: "", price_minor: 0, extra_duration_min: 0, is_active: true },
    fields: [
      { key: "title", label: "Название опции", type: "text", required: true },
      { key: "price_amount", label: "Цена, валюта салона", type: "money", min: 0 },
      { key: "extra_duration_min", label: "Дополнительное время, минут", type: "number", min: 0, max: 240 },
      { key: "is_active", label: "Активно", type: "checkbox" }
    ]
  },
  schedules: {
    path: "/admin/schedules", label: "Графики мастеров",
    columns: ["master_id", "weekday", "start_time", "end_time"],
    template: { master_id: null, weekday: 0, start_time: "09:00", end_time: "18:00" },
    fields: [
      { key: "master_id", label: "Мастер", type: "select", source: "masters", required: true },
      { key: "weekday", label: "День недели", type: "select", required: true, options: weekDays.map((day,index)=>({value:index,label:day.label})) },
      { key: "start_time", label: "Начало смены", type: "time", required: true },
      { key: "end_time", label: "Окончание смены", type: "time", required: true }
    ]
  },
  "time-blocks": {
    path: "/admin/time-blocks", label: "Блокировки времени",
    columns: ["master_id", "room_id", "start_at", "end_at", "reason"],
    template: { master_id: null, room_id: null, start_at: "", end_at: "", reason: "" },
    fields: [
      { key: "master_id", label: "Мастер (если блокировка мастера)", type: "select", source: "masters", optional: true },
      { key: "room_id", label: "Помещение (если блокировка помещения)", type: "select", source: "rooms", optional: true },
      { key: "start_at", label: "Начало", type: "datetime-local", required: true },
      { key: "end_at", label: "Окончание", type: "datetime-local", required: true },
      { key: "reason", label: "Причина", type: "text", wide: true, maxlength: 300 }
    ]
  }
};
const config = computed(() => configs[section.value]);
const filteredServices = computed(() => {
  const query = search.value.trim().toLowerCase();
  return rows.value.filter((row) => {
    const matchesText = !query || [row.title, row.slug, row.short_desc].some((value) => String(value || "").toLowerCase().includes(query));
    const matchesCategory = !categoryFilter.value || Number(row.category_id) === Number(categoryFilter.value);
    const matchesStatus = serviceStatusFilter.value === "all" || (serviceStatusFilter.value === "active" ? row.is_active : !row.is_active);
    return matchesText && matchesCategory && matchesStatus;
  });
});
const filteredCategories = computed(() => categories.value.filter((category) =>
  categoryStatusFilter.value === "all" || (categoryStatusFilter.value === "active" ? category.is_active : !category.is_active)
));
const title = computed(() => {
  const all = [...navMain, ...navContent, ...navOperations];
  return all.find((item) => item.id === section.value)?.label || "AQUASPA";
});
const description = computed(() => ({
  dashboard: "Спокойная и точная картина операционной работы салона.",
  bookings: "Управляйте записями, деталями визита и статусами гостей.",
  waitlist: "Гости, ожидающие подходящее свободное время.",
  categories: "Создавайте разделы и управляйте структурой публичного меню.",
  services: "Редактируйте ритуалы, цены, длительность и визуальный контент карточек.",
  media: "Фото и видео, загруженные на файловое хранилище проекта.",
  "promo-videos": "Видео-зоны на главной странице сайта AQUASPA.",
  masters: "Профили и направления работы специалистов.",
  rooms: "Термальные зоны и помещения, участвующие в расчёте доступности.",
  addons: "Дополнительные ритуалы и опции к выбранным услугам.",
  schedules: "Регулярные недельные смены мастеров.",
  "time-blocks": "Разовые исключения доступности для мастеров и помещений.",
  settings: "Правила записи, часовой пояс и расписание работы.",
  "audit-log": "История изменений, совершённых из административной панели."
} as Record<string,string>)[section.value] || "");
const sectionEyebrow = computed(() => ({
  dashboard:"ОБЗОР / AQUASPA",
  categories:"КАТАЛОГ / РАЗДЕЛЫ",
  services:"КАТАЛОГ / УСЛУГИ",
  media:"КОНТЕНТ / МЕДИА",
  bookings:"ОПЕРАЦИИ / БРОНИРОВАНИЯ"
} as Record<string,string>)[section.value] || "УПРАВЛЕНИЕ / AQUASPA");
const columns = computed(() =>
  section.value === "bookings" ? ["code","service_title","guest_name","guest_phone","start_at","price_minor","status"] :
  section.value === "waitlist" ? ["guest_name","guest_phone","desired_date","time_from","time_to","personal_data_consent","consent_at","status"] :
  section.value === "audit-log" ? ["admin_id","action","entity","entity_id","created_at"] :
  section.value === "services" ? ["title","slug","duration_min","price_minor","is_active"] :
  config.value?.columns || []
);
const editorTitle = computed(() => {
  if (section.value === "services") return editingId.value ? "Услуга: " + (form.value.title?.trim() || ("без названия · #" + editingId.value)) : "Новая услуга";
  if (section.value === "categories") return editingId.value ? "Редактировать раздел" : "Новый раздел каталога";
  return (config.value?.label || "Запись") + (editingId.value ? " · редактирование" : " · создание");
});
const todayLabel = new Intl.DateTimeFormat("ru-RU", { dateStyle: "full" }).format(new Date());

function initials(value: string) { return value.split("@")[0].split(/[._-]/).map((part) => part[0] || "").join("").slice(0,2).toUpperCase(); }
function plural(value: number, forms: string[]) { const n=Math.abs(value)%100; const n1=n%10; if(n>10&&n<20)return forms[2]; if(n1>1&&n1<5)return forms[1]; if(n1===1)return forms[0]; return forms[2]; }
function money(minor: unknown) { const value=Number(minor || 0)/currencyScale.value; return new Intl.NumberFormat("ru-RU",{style:"currency",currency:settings.value.currency || "RUB",minimumFractionDigits:0,maximumFractionDigits:currencyDigits.value ?? 2}).format(value); }
function bytes(size: number) { if(size<1024)return size+" Б"; if(size<1024*1024)return (size/1024).toFixed(0)+" КБ"; return (size/1024/1024).toFixed(1)+" МБ"; }
function dateTime(value: unknown) {
  if(!value)return "—";
  const d=new Date(String(value));
  if(Number.isNaN(d.getTime()))return String(value);
  const timeZone = typeof settings.value.salon_timezone === "string"
    ? settings.value.salon_timezone
    : undefined;
  return new Intl.DateTimeFormat("ru-RU",{
    dateStyle:"short",
    timeStyle:"short",
    ...(timeZone ? {timeZone} : {})
  }).format(d);
}
function formatValue(value: unknown) {
  if(value===null||value===undefined||value==="")return "—";
  if(typeof value==="boolean")return value?"Да":"Нет";
  if(typeof value==="object")return JSON.stringify(value);
  if(typeof value==="string" && /^\d{4}-\d{2}-\d{2}T/.test(value))return dateTime(value);
  return String(value);
}
function statusName(status: string) { return ({pending:"Ожидает",confirmed:"Подтверждена",completed:"Завершена",cancelled:"Отменена",no_show:"Неявка",expired:"Истекла",waiting:"Ожидает",notified:"Уведомлён",booked:"Записан"} as Record<string,string>)[status] || status; }
function label(key: string) { return ({id:"ID",code:"Код",service_title:"Услуга",guest_name:"Гость",guest_phone:"Телефон",guest_email:"Email",start_at:"Начало",end_at:"Окончание",price_minor:"Стоимость",status:"Статус",title:"Название",slug:"Адрес",is_active:"Активность",full_name:"Мастер",specialty:"Специализация",experience_years:"Опыт, лет",capacity:"Вместимость",zone_type:"Тип зоны",temp_c:"Температура",humidity_pct:"Влажность",extra_duration_min:"Доп. минуты",master_id:"ID мастера",room_id:"ID помещения",weekday:"День недели",start_time:"С",end_time:"До",reason:"Причина",desired_date:"Дата",time_from:"С",time_to:"До",admin_id:"ID сотрудника",action:"Действие",entity:"Сущность",entity_id:"ID сущности",created_at:"Создано",personal_data_consent:"Согласие на ПД",consent_at:"Согласие от"} as Record<string,string>)[key] || key; }

async function csrfInit() {
  const response = await fetch(BASE + "/admin/auth/csrf", { credentials: "include" });
  if (!response.ok) throw new Error("Не удалось начать защищённую сессию");
  csrf = (await response.json()).csrf_token;
}
async function api<T=any>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method || "GET").toUpperCase();
  const headers = new Headers(init.headers);
  headers.set("Accept","application/json");
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) headers.set("Content-Type","application/json");
  if (["POST","PATCH","DELETE","PUT"].includes(method)) {
    if (!csrf) await csrfInit();
    headers.set("X-CSRF-Token",csrf);
  }
  let response = await fetch(BASE + path,{...init,method,headers,credentials:"include"});
  if (response.status === 401 && !path.startsWith("/admin/auth/")) {
    await api("/admin/auth/refresh",{method:"POST"});
    response = await fetch(BASE + path,{...init,method,headers,credentials:"include"});
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new Error(body?.message || body?.detail?.message || body?.detail || "Ошибка API " + response.status);
  return body as T;
}
async function signIn() {
  busy.value=true;error.value="";
  try {
    await csrfInit();
    const data=await api<{admin:Identity}>("/admin/auth/login",{method:"POST",headers:{"X-Login-Email":email.value.toLowerCase()},body:JSON.stringify({email:email.value,password:password.value})});
    identity.value=data.admin;password.value="";await select("dashboard");
  } catch(e) { error.value=e instanceof Error?e.message:"Не удалось войти"; }
  finally { busy.value=false; }
}
async function signOut() {
  try { await api("/admin/auth/logout",{method:"POST"}); } catch { /* local logout must remain available */ }
  identity.value=null;csrf="";rows.value=[];media.value=[];dashboard.value={};
}
async function select(next: string) { section.value=next;page.value=1;menuOpen.value=false;search.value="";error.value="";notice.value="";await load(); }

async function fetchOptions() {
  const [rooms,addons,masters,services,library,salonSettings]=await Promise.all([
    api("/admin/rooms?page_size=100"),api("/admin/addons?page_size=100"),
    api("/admin/masters?page_size=100"),api("/admin/services?page_size=100"),
    api("/admin/media?page_size=100"),api("/admin/settings")
  ]);
  settings.value=salonSettings;
  options.value={rooms:rooms.items||[],addons:addons.items||[],masters:masters.items||[],services:services.items||[],media:library.items||[]};
}
async function load() {
  if(!identity.value)return;
  loading.value=true;error.value="";
  try {
    if(!settings.value.currency) settings.value=await api("/admin/settings");
    if(section.value==="dashboard"){dashboard.value=await api("/admin/dashboard");return;}
    if(section.value==="categories"){categories.value=await api("/admin/categories");total.value=categories.value.length;return;}
    if(section.value==="media"){
      const query=new URLSearchParams({page:String(page.value),page_size:String(pageSize)});
      if(mediaFilter.value)query.set("media_type",mediaFilter.value);
      const result=await api("/admin/media?"+query);media.value=result.items;total.value=result.total;return;
    }
    if(section.value==="promo-videos"){videos.value=await api("/admin/promo-videos");return;}
    if(section.value==="settings"){
      settings.value=await api("/admin/settings");
      const current=settings.value.working_hours||{};
      workingHours.value=Object.fromEntries(weekDays.map((day)=>[day.id,{
        closed:current[day.id]?.closed===true,
        start:current[day.id]?.start||"09:00",
        end:current[day.id]?.end||"21:00"
      }]));
      return;
    }
    const path=config.value?.path || (section.value==="bookings"?"/admin/bookings":section.value==="waitlist"?"/admin/waitlist":"/admin/audit-log");
    const query=new URLSearchParams({page:String(page.value),page_size:String(pageSize)});
    if(section.value==="services" && serviceStatusFilter.value!=="all") {
      query.set("is_active",String(serviceStatusFilter.value==="active"));
    }
    if(statusFilter.value)query.set("status",statusFilter.value);
    if(section.value==="bookings"){
      if(dateFrom.value)query.set("date_from",dateFrom.value);
      if(dateTo.value)query.set("date_to",dateTo.value);
    }
    const result=await api(path+"?"+query);
    rows.value=result.items||[];total.value=result.total||0;
    if(section.value==="services"){
      const [categoryRows,roomRows,masterRows]=await Promise.all([
        api("/admin/categories"),api("/admin/rooms?page_size=100"),api("/admin/masters?page_size=100")
      ]);
      categories.value=categoryRows;
      options.value={...options.value,rooms:roomRows.items||[],masters:masterRows.items||[]};
    }
  } catch(e) { error.value=e instanceof Error?e.message:"Не удалось загрузить данные"; }
  finally { loading.value=false; }
}
function defaultRoomIds(categoryId: number): number[] {
  const category = categories.value.find((item) => item.id === categoryId);
  const zoneByCategory: Record<string, string> = { banya: "banya", hammam: "hammam", sauna: "sauna", spa: "spa_room" };
  const zone = category ? zoneByCategory[category.slug] : undefined;
  return options.value.rooms.filter((room) => room.is_active && zone && room.zone_type === zone).map((room) => room.id);
}
async function openCreate() {
  editingId.value=null;editorError.value="";
  try { await fetchOptions(); } catch(e) { error.value=e instanceof Error?e.message:"Не удалось загрузить справочники";return; }
  if(section.value==="services") {
    const categoryId = categories.value.find(c=>c.is_active)?.id || 0;
    form.value={category_id:categoryId,slug:"",title:"",short_desc:"",description:"",duration_min:60,buffer_min:15,price_amount:0,requires_master:false,min_lead_minutes:60,is_featured:false,is_active:true,sort_order:0,room_ids:defaultRoomIds(categoryId),master_ids:[],addon_ids:[],media_ids:[]};
  }
  else if(section.value==="categories") form.value={slug:"",title:"",description:"",sort_order:0,is_active:true};
  else form.value=JSON.parse(JSON.stringify(config.value?.template||{}));
  editorOpen.value=true;
}
async function editService(row: Row) {
  editingId.value=row.id;editorError.value="";
  try { await fetchOptions(); form.value={...row,price_amount:Number(row.price_minor||0)/currencyScale.value,room_ids:(row.room_ids||[]).map(Number),master_ids:(row.master_ids||[]).map(Number),media_ids:(row.media_ids||row.media?.map((m:Row)=>m.id)||[]).map(Number)};editorOpen.value=true; }
  catch(e){error.value=e instanceof Error?e.message:"Не удалось загрузить медиатеку";}
}
async function editCategory(row: Row) { editingId.value=row.id;form.value={slug:row.slug,title:row.title,description:row.description,sort_order:row.sort_order,is_active:row.is_active};editorError.value="";editorOpen.value=true; }
async function openEdit(row: Row) {
  editingId.value=row.id;editorError.value="";
  try { await fetchOptions(); const copy={...row}; if(section.value==="addons")copy.price_amount=Number(copy.price_minor||0)/currencyScale.value; if(section.value==="time-blocks"){copy.start_at=toLocalDateTime(copy.start_at);copy.end_at=toLocalDateTime(copy.end_at);} form.value=copy;editorOpen.value=true; }
  catch(e){error.value=e instanceof Error?e.message:"Не удалось загрузить данные формы";}
}
function toLocalDateTime(value: string) { if(!value)return "";const d=new Date(value);const local=new Date(d.getTime()-d.getTimezoneOffset()*60000);return local.toISOString().slice(0,16); }
function categoryTitle(id: number) { return categories.value.find(c=>c.id===id)?.title || "Раздел не выбран"; }
function roomNames(ids: number[]) { const names=ids.map((id)=>options.value.rooms.find((room)=>room.id===id)?.name).filter(Boolean);return names.length?names.join(", "):"не назначены"; }
function masterNames(ids: number[]) { const names=ids.map((id)=>options.value.masters.find((master)=>master.id===id)?.full_name).filter(Boolean);return names.length?names.join(", "):"не назначены"; }
function fieldOptions(field: Field) {
  if(field.options)return field.options;
  const source=field.source==="rooms"?options.value.rooms:field.source==="addons"?options.value.addons:field.source==="masters"?options.value.masters:options.value.services;
  return source.map((row)=>({value:row.id,label:row.title||row.name||row.full_name}));
}
async function saveEditor() {
  saving.value=true;editorError.value="";
  try {
    if(section.value==="services"){
      const payload: Row = {...form.value,price_minor:Math.round(Number(form.value.price_amount||0)*currencyScale.value)};
      delete payload.price_amount;delete payload.media;
      const path="/admin/services"+(editingId.value?"/"+editingId.value:"");
      await api(path,{method:editingId.value?"PATCH":"POST",body:JSON.stringify(payload)});
    } else if(section.value==="categories"){
      const path="/admin/categories"+(editingId.value?"/"+editingId.value:"");
      await api(path,{method:editingId.value?"PATCH":"POST",body:JSON.stringify(form.value)});
    } else {
      const payload={...form.value};
      if(section.value==="addons"){payload.price_minor=Math.round(Number(payload.price_amount||0)*currencyScale.value);delete payload.price_amount;}
      if(section.value==="time-blocks"){
        payload.master_id=payload.master_id?Number(payload.master_id):null;
        payload.room_id=payload.room_id?Number(payload.room_id):null;
        payload.start_at=new Date(payload.start_at).toISOString();payload.end_at=new Date(payload.end_at).toISOString();
      }
      const path=config.value!.path+(editingId.value?"/"+editingId.value:"");
      await api(path,{method:editingId.value?"PATCH":"POST",body:JSON.stringify(payload)});
    }
    editorOpen.value=false;notice.value="Изменения сохранены.";await load();
  } catch(e) { editorError.value=e instanceof Error?e.message:"Проверьте поля формы"; }
  finally { saving.value=false; }
}
async function uploadLibraryFiles(event: Event) {
  const input=event.target as HTMLInputElement;
  const files=Array.from(input.files||[]);if(!files.length)return;
  for(const file of files) {
    const kind=file.type.startsWith("video/")?"video":"image";
    await uploadMediaFile(file,kind);
  }
  input.value="";await load();
}
async function uploadForService(event: Event) {
  const input=event.target as HTMLInputElement;const files=Array.from(input.files||[]);
  for(const file of files){const kind=file.type.startsWith("video/")?"video":"image";const asset=await uploadMediaFile(file,kind);if(asset)form.value.media_ids=[...new Set([...(form.value.media_ids||[]),asset.id])];}
  input.value="";
}
async function uploadMediaFile(file: File, kind: "image"|"video"): Promise<Media|null> {
  try {
    const body=new FormData();body.append("file",file);
    const asset=await api<Media>("/admin/media/upload?"+new URLSearchParams({kind,alt_text:file.name}),{method:"POST",body});
    notice.value="Файл загружен в медиатеку.";options.value.media=[asset,...options.value.media];
    return asset;
  } catch(e) { error.value=e instanceof Error?e.message:"Файл не загружен";return null; }
}
async function saveMediaAlt(asset: Media) { try { await api("/admin/media/"+asset.id,{method:"PATCH",body:JSON.stringify({alt_text:asset.alt_text})});notice.value="Описание обновлено."; } catch(e){error.value=String(e);} }
async function deleteMedia(asset: Media) {
  if(asset.usage_count>0)return;
  if(!confirm("Удалить файл из медиатеки и с диска проекта?"))return;
  try{await api("/admin/media/"+asset.id,{method:"DELETE"});await load();notice.value="Файл удалён."; }catch(e){error.value=e instanceof Error?e.message:"Файл не удалён";}
}
async function setCategoryActive(category: Row, isActive: boolean) {
  if(!confirm(`${isActive ? "Опубликовать" : "Скрыть"} раздел «${category.title}» на публичном сайте?`))return;
  try{
    await api("/admin/categories/"+category.id,{method:"PATCH",body:JSON.stringify({slug:category.slug,title:category.title,description:category.description||"",sort_order:category.sort_order||0,is_active:isActive})});
    await load();notice.value=isActive?"Раздел опубликован.":"Раздел скрыт и перемещён в фильтр «Скрытые».";
  }catch(e){error.value=e instanceof Error?e.message:"Не удалось изменить раздел";}
}
async function setServiceActive(service: Row, isActive: boolean) {
  if(!confirm(`${isActive ? "Опубликовать" : "Скрыть"} услугу «${service.title || ("#" + service.id)}» на публичном сайте?`))return;
  try{
    await api("/admin/services/"+service.id,{method:"PATCH",body:JSON.stringify({...service,is_active:isActive})});
    await load();notice.value=isActive?"Услуга опубликована.":"Услуга скрыта и перемещена в фильтр «Скрытые».";
  }catch(e){error.value=e instanceof Error?e.message:"Не удалось изменить услугу";}
}
async function deactivateRow(row: Row) {
  if(!config.value||!confirm("Отключить эту запись?"))return;
  try{await api(config.value.path+"/"+row.id,{method:"DELETE"});await load();notice.value="Запись отключена."; }catch(e){error.value=e instanceof Error?e.message:"Не удалось изменить запись";}
}
async function changeStatus(row: Row,event: Event) {
  const status=(event.target as HTMLSelectElement).value;
  const path=section.value==="bookings"?"/admin/bookings/"+row.id+"/status":"/admin/waitlist/"+row.id;
  try{await api(path,{method:"PATCH",body:JSON.stringify({status})});await load();notice.value="Статус обновлён."; }catch(e){error.value=e instanceof Error?e.message:"Статус не изменён";await load();}
}
async function bookingDetail(row: Row) { try{detail.value=await api("/admin/bookings/"+row.id);}catch(e){error.value=String(e);} }
async function saveSettings() {
  try {
    const hours=Object.fromEntries(weekDays.map(day=>[day.id,workingHours.value[day.id].closed?{closed:true}:{start:workingHours.value[day.id].start,end:workingHours.value[day.id].end}]));
    const payload={...settings.value,working_hours:hours};await api("/admin/settings",{method:"PATCH",body:JSON.stringify(payload)});
    notice.value="Настройки сохранены.";await load();
  } catch(e){error.value=e instanceof Error?e.message:"Проверьте параметры";}
}
async function saveVideo(video: Row) {
  try{await api("/admin/promo-videos/"+video.slot_key,{method:"PATCH",body:JSON.stringify({title:video.title,subtitle:video.subtitle,is_active:video.is_active,sort_order:video.sort_order})});notice.value="Промо-блок обновлён.";await load();}
  catch(e){error.value=e instanceof Error?e.message:"Не удалось обновить видео";}
}
async function uploadPromo(event: Event,slot: string,kind: string) {
  const input=event.target as HTMLInputElement;const file=input.files?.[0];if(!file)return;
  const body=new FormData();body.append("file",file);
  try{await api("/admin/promo-videos/"+slot+"/upload?kind="+kind,{method:"POST",body});notice.value="Медиа для промо-блока загружено.";await load();}
  catch(e){error.value=e instanceof Error?e.message:"Загрузка не удалась";}
  finally{input.value="";}
}

onMounted(async()=>{
  try{await csrfInit();identity.value=await api<Identity>("/admin/auth/me");await load();}
  catch{identity.value=null;}
});
</script>
