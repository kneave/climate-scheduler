import { LitElement, html, css, nothing } from 'lit';
import { customElement, property, state } from 'lit/decorators.js';

interface SchedulerClimateState {
  state: string;
  attributes: {
    group_name?: string;
    member_entities?: string[];
    schedule_enabled?: boolean;
  };
}

interface FeatureHass {
  states: Record<string, SchedulerClimateState | undefined>;
  callService(domain: string, service: string, data: Record<string, string>): Promise<unknown>;
}

interface FeatureContext {
  entity_id?: string;
}

const FEATURE_TYPE = 'custom:climate-scheduler-controls';
const HVAC_FEATURE = { type: 'climate-hvac-modes', hvac_modes: ['auto', 'off'] };

function isSupported(hass: FeatureHass, context: FeatureContext): boolean {
  const entityId = context.entity_id;
  const attributes = entityId ? hass.states[entityId]?.attributes : undefined;
  return Boolean(
    entityId?.startsWith('climate.') &&
    attributes?.group_name &&
    Array.isArray(attributes.member_entities)
  );
}

@customElement('climate-scheduler-controls')
export class ClimateSchedulerControls extends LitElement {
  @property({ attribute: false }) hass?: FeatureHass;
  @property({ attribute: false }) context?: FeatureContext;
  @state() private _busy = false;
  @state() private _error = '';

  static getStubConfig() {
    return { type: FEATURE_TYPE };
  }

  setConfig(config: { type: string }): void {
    if (config?.type !== FEATURE_TYPE) {
      throw new Error('Invalid Climate Scheduler controls configuration');
    }
  }

  static styles = css`
    :host {
      display: block;
    }
    .controls {
      display: flex;
      align-items: center;
      gap: var(--feature-button-spacing, 12px);
    }
    hui-card-feature {
      flex: 1;
      min-width: 0;
    }
    button {
      flex: 0 0 var(--feature-height, 42px);
      height: var(--feature-height, 42px);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border: none;
      border-radius: var(--feature-border-radius, 12px);
      background: var(--secondary-background-color, #eee);
      color: var(--primary-text-color, #212121);
      cursor: pointer;
    }
    button:disabled {
      opacity: 0.4;
      cursor: default;
    }
    button:focus-visible {
      outline: 2px solid var(--primary-color, #03a9f4);
      outline-offset: 2px;
    }
    .error {
      margin: 8px 0 0;
      color: var(--error-color, #db4437);
    }
  `;

  protected render() {
    const hass = this.hass;
    const context = this.context;
    if (!hass || !context || !isSupported(hass, context)) {
      return nothing;
    }
    const stateObj = context.entity_id ? hass.states[context.entity_id] : undefined;
    const disabled = this._busy || stateObj?.state !== 'auto' ||
      stateObj.attributes.schedule_enabled !== true ||
      !stateObj.attributes.member_entities?.length;

    return html`
      <div class="controls">
        <hui-card-feature
          .hass=${hass}
          .context=${context}
          .feature=${HVAC_FEATURE}
        ></hui-card-feature>
        <button
          type="button"
          title="Advance schedule"
          aria-label="Advance schedule"
          aria-busy=${this._busy}
          ?disabled=${disabled}
          @click=${this._advance}
        >
          <ha-icon icon="mdi:clock-fast" aria-hidden="true"></ha-icon>
        </button>
      </div>
      ${this._error ? html`<p class="error" role="alert">${this._error}</p>` : nothing}
    `;
  }

  private async _advance(event: Event): Promise<void> {
    event.stopPropagation();
    if (this._busy) return;
    this._busy = true;
    this._error = '';
    try {
      const hass = this.hass;
      const entityId = this.context?.entity_id;
      const groupName = entityId ? hass?.states[entityId]?.attributes.group_name : undefined;
      if (!hass || !groupName) {
        throw new Error('Climate Scheduler group is unavailable');
      }
      await hass.callService('climate_scheduler', 'advance_group', {
        schedule_id: groupName,
      });
    } catch (error) {
      console.error('[Climate Scheduler] Failed to advance schedule:', error);
      this._error = `Unable to advance schedule: ${error instanceof Error ? error.message : String(error)}`;
    } finally {
      this._busy = false;
    }
  }
}

declare global {
  interface Window {
    customCardFeatures?: {
      type: string;
      name: string;
      isSupported: typeof isSupported;
    }[];
  }
  interface HTMLElementTagNameMap {
    'climate-scheduler-controls': ClimateSchedulerControls;
  }
}

window.customCardFeatures = window.customCardFeatures || [];
window.customCardFeatures.push({
  type: 'climate-scheduler-controls',
  name: 'Climate Scheduler controls',
  isSupported,
});
