// У d3-force-3d нет своих типов; графу нужна только сила столкновений.
declare module "d3-force-3d" {
  type Collide = ((alpha: number) => void) & { iterations: (n: number) => Collide };
  export function forceCollide<N>(radius: (node: N) => number): Collide;
}
